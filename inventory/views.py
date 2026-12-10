from django.shortcuts import render

# Create your views here.
from django.shortcuts import render
from django.db.models import F

from .models import Category, Product


def dashboard(request):
    context = {
        "total_products": Product.objects.count(),
        "total_categories": Category.objects.count(),
        "low_stock_count": Product.objects.filter(
            quantity__lte=F("reorder_level")
        ).count(),
    }
    return render(request, "inventory/dashboard.html", context)



