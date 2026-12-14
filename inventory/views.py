
# Create your views here.
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render

from .decorators import owner_required
from .forms import ProductForm
from .models import Category, Product

from .models import Category, Product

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
            Q(nameicontains=query) | Q(barcodeicontains=query)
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


