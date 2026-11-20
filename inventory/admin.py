from django.contrib import admin

# Register your models here.

from django.contrib import admin
from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    search_fields = ["name"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "selling_price", "quantity", "expiry_date"]
    list_filter = ["category", "expiry_date"]
    search_fields = ["name", "barcode"]






















































