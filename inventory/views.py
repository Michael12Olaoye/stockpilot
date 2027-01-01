
# Create your views here.
import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .decorators import owner_required
from .forms import ProductForm, StockAdjustForm
from .models import Category, Product, Sale, SaleItem, StockMovement
from .services import StockError, change_stock, set_stock

@login_required
def dashboard(request):
    context = {
        "total_products": Product.objects.count(),
        "total_categories": Category.objects.count(),
        "low_stock_count": Product.objects.filter(
            quantity__lte=F("reorder_level")
        ).count(),
    }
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
        Sale.objects.select_related("cashier").prefetch_related("items__product"),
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






















