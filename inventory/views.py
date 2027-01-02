
# Create your views here.
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from .analytics import PROFIT, daily_sales, day_bounds, sales_summary, top_products
from .decorators import owner_required
from .forms import ProductForm, StockAdjustForm
from .models import Category, Product, Sale, SaleItem, StockMovement
from .services import StockError, change_stock, set_stock\
    
    
    
@login_required
def dashboard(request):
    is_owner = request.user.profile.is_owner
    today = timezone.localdate()

    low_stock = Product.objects.filter(quantity__lte=F("reorder_level"))
    expiring = Product.objects.filter(
        quantity__gt=0,
        expiry_date__isnull=False,
        expiry_date__lte=today + timedelta(days=30),
    ).order_by("expiry_date")

    context = {
        "is_owner": is_owner,
        "total_products": Product.objects.count(),
        "total_categories": Category.objects.count(),
        "low_stock_count": low_stock.count(),
        "low_stock": low_stock.order_by("quantity")[:8],
        "expiring": expiring[:8],
    }

    if is_owner:
        day_start, day_end = day_bounds(today)
        month_start = day_bounds(today - timedelta(days=29))[0]
        labels, values = daily_sales()
        context.update({
            "today": sales_summary(day_start, day_end),
            "top_products": top_products(month_start, day_end),
            "chart_labels": labels,
            "chart_values": values,
        })
    return render(request, "inventory/dashboard.html", context)

@login_required
def product_list(request):
    query = request.GET.get("q", "")
    products = Product.objects.select_related("category")
    if query:
        products = products.filter(
            Q(name__icontains=query) | Q(barcode__icontains=query)
        )
    return render(request, "inventory/product_list.html", {
        "products": products,
        "query": query,
    })


@login_required
@owner_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if form.is_valid():
        with transaction.atomic():
            product = form.save()
            if product.quantity > 0:
                StockMovement.objects.create(
                    product=product,
                    kind=StockMovement.Kind.OPENING,
                    quantity_change=product.quantity,
                    quantity_before=0,
                    quantity_after=product.quantity,
                    note="Opening stock",
                    created_by=request.user,
                )
        messages.success(request, "Product added.")
        return redirect("product_list")
    return render(request, "inventory/product_form.html", {
        "form": form, "title": "Add product",
    })


@login_required
@owner_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if form.is_valid():
        form.save()
        messages.success(request, "Product updated.")
        return redirect("product_list")
    return render(request, "inventory/product_form.html", {
        "form": form, "title": "Edit product",
    })

@login_required
def sale_create(request):
    products = Product.objects.filter(quantity__gt=0).exclude(
        expiry_date__lt=timezone.localdate()
    )
    return render(request, "inventory/sale_form.html", {
        "products": products,
        "payment_methods": Sale.Payment.choices,
    })

class CheckoutError(Exception):
    pass


@login_required
@require_POST
def checkout(request):
    key = ""
    try:
        data = json.loads(request.body)
        cart = data["items"]
        payment = data["payment_method"]
        key = str(data.get("idempotency_key") or "")[:64]
        if not cart or payment not in Sale.Payment.values:
            raise CheckoutError("Cart is empty or payment method is invalid.")

        existing = Sale.objects.filter(idempotency_key=key).first() if key else None
        if existing:
            return JsonResponse({"receipt_url": reverse("sale_receipt", args=[existing.pk])})

        with transaction.atomic():
            sale = Sale.objects.create(
                cashier=request.user,
                payment_method=payment,
                idempotency_key=key or None,
            )
            total = Decimal("0")
            for row in sorted(cart, key=lambda r: int(r["id"])):
                qty = int(row["quantity"])
                if qty < 1:
                    raise CheckoutError("Quantity must be at least 1.")
                product = Product.objects.get(pk=row["id"])
                if product.is_expired:
                    raise CheckoutError(f"{product.name} has expired and cannot be sold.")
                product = change_stock(
                    product.pk, -qty, StockMovement.Kind.SALE,
                    user=request.user, note=f"Sale #{sale.pk}", sale=sale,
                )
                SaleItem.objects.create(
                    sale=sale,
                    product=product,
                    quantity=qty,
                    unit_price=product.selling_price,
                    unit_cost=product.cost_price,
                )
                total += product.selling_price * qty
            sale.total = total
            sale.save(update_fields=["total"])
    except IntegrityError:
        existing = Sale.objects.filter(idempotency_key=key).first() if key else None
        if existing:
            return JsonResponse({"receipt_url": reverse("sale_receipt", args=[existing.pk])})
        return JsonResponse({"error": "Could not save the sale. Please try again."}, status=400)
    except (CheckoutError, StockError) as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    except (ValueError, KeyError, TypeError, Product.DoesNotExist):
        return JsonResponse({"error": "Invalid cart data."}, status=400)

    return JsonResponse({"receipt_url": reverse("sale_receipt", args=[sale.pk])})


@login_required
def sale_receipt(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related("cashier", "voided_by").prefetch_related("items__product"),
        pk=pk,
    )
    if not request.user.profile.is_owner and sale.cashier != request.user:
        raise PermissionDenied
    return render(request, "inventory/sale_receipt.html", {"sale": sale})


@login_required
@owner_required
def stock_adjust(request):
    form = StockAdjustForm(request.POST or None)
    if form.is_valid():
        data = form.cleaned_data
        product, qty, kind = data["product"], data["quantity"], data["kind"]
        try:
            if kind == "count":
                set_stock(product.pk, qty, user=request.user, note=data["note"])
            else:
                kinds = {
                    "received": (qty, StockMovement.Kind.RECEIVED),
                    "damaged": (-qty, StockMovement.Kind.DAMAGED),
                    "expired": (-qty, StockMovement.Kind.EXPIRED),
                }
                delta, movement_kind = kinds[kind]
                change_stock(
                    product.pk, delta, movement_kind,
                    user=request.user, note=data["note"],
                )
        except StockError as exc:
            form.add_error(None, str(exc))
        else:
            messages.success(request, "Stock updated.")
            return redirect("stock_history")
    return render(request, "inventory/stock_form.html", {"form": form})


@login_required
@owner_required
def stock_history(request):
    movements = StockMovement.objects.select_related("product", "created_by")[:200]
    return render(request, "inventory/stock_history.html", {"movements": movements})



def _parse_date(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None


@login_required
def sale_list(request):
    is_owner = request.user.profile.is_owner
    sales = Sale.objects.select_related("cashier")
    if not is_owner:
        sales = sales.filter(cashier=request.user)

    start = _parse_date(request.GET.get("from"))
    end = _parse_date(request.GET.get("to"))
    payment = request.GET.get("payment", "")
    status = request.GET.get("status", "")
    cashier_id = request.GET.get("cashier", "")

    if start:
        sales = sales.filter(created_at__gte=day_bounds(start)[0])
    if end:
        sales = sales.filter(created_at__lt=day_bounds(end)[1])
    if payment in Sale.Payment.values:
        sales = sales.filter(payment_method=payment)
    if status in Sale.Status.values:
        sales = sales.filter(status=status)
    if is_owner and cashier_id.isdigit():
        sales = sales.filter(cashier_id=int(cashier_id))

    completed = sales.filter(status=Sale.Status.COMPLETED)
    revenue = completed.aggregate(total=Sum("total"))["total"] or Decimal("0")
    profit = None
    if is_owner:
        profit = SaleItem.objects.filter(sale__in=completed).aggregate(
            total=Sum(PROFIT)
        )["total"] or Decimal("0")

    page = Paginator(sales, 25).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "inventory/sale_list.html", {
        "page": page,
        "is_owner": is_owner,
        "revenue": revenue,
        "profit": profit,
        "querystring": params.urlencode(),
        "payment_methods": Sale.Payment.choices,
        "statuses": Sale.Status.choices,
        "cashiers": (
            get_user_model().objects.filter(sales__isnull=False)
            .distinct().order_by("username") if is_owner else []
        ),
        "f": {
            "start": request.GET.get("from", ""),
            "end": request.GET.get("to", ""),
            "payment": payment,
            "status": status,
            "cashier": cashier_id,
        },
    })


@login_required
@owner_required
@require_POST
def sale_void(request, pk):
    reason = request.POST.get("reason", "").strip()[:200]
    if not reason:
        messages.error(request, "Please enter a reason for voiding.")
        return redirect("sale_receipt", pk=pk)

    with transaction.atomic():
        sale = get_object_or_404(Sale.objects.select_for_update(), pk=pk)
        if sale.is_voided:
            messages.error(request, "This sale is already voided.")
            return redirect("sale_receipt", pk=sale.pk)
        for item in sale.items.order_by("product_id"):
            change_stock(
                item.product_id, item.quantity, StockMovement.Kind.VOID,
                user=request.user, note=f"Void sale #{sale.pk}", sale=sale,
            )
        sale.status = Sale.Status.VOIDED
        sale.voided_at = timezone.now()
        sale.voided_by = request.user
        sale.void_reason = reason
        sale.save(update_fields=["status", "voided_at", "voided_by", "void_reason"])

    messages.success(request, "Sale voided and stock returned.")
    return redirect("sale_receipt", pk=sale.pk)


















