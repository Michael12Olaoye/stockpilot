
# Create your views here.
import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .decorators import owner_required
from .forms import ProductForm
from .models import Category, Product, Sale, SaleItem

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
        form.save()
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
    products = Product.objects.filter(quantity__gt=0)
    return render(request, "inventory/sale_form.html", {
        "products": products,
        "payment_methods": Sale.Payment.choices,
    })


class CheckoutError(Exception):
    pass


@login_required
@require_POST
def checkout(request):
    try:
        data = json.loads(request.body)
        cart = data["items"]
        payment = data["payment_method"]
        if not cart or payment not in Sale.Payment.values:
            raise CheckoutError("Cart is empty or payment method is invalid.")

        with transaction.atomic():
            sale = Sale.objects.create(cashier=request.user, payment_method=payment)
            total = Decimal("0")
            for row in cart:
                qty = int(row["quantity"])
                if qty < 1:
                    raise CheckoutError("Quantity must be at least 1.")
                product = Product.objects.select_for_update().get(pk=row["id"])
                if product.quantity < qty:
                    raise CheckoutError(
                        f"Only {product.quantity} of {product.name} left."
                    )
                product.quantity -= qty
                product.save(update_fields=["quantity", "updated_at"])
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
    except CheckoutError as exc:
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
