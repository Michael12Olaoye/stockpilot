from django.contrib import admin
from .models import Category, Product, Profile, Sale, SaleItem 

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

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "phone"]
    list_editable = ["role"]

class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0
    can_delete = False
    readonly_fields = ["product", "quantity", "unit_price", "unit_cost"]


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ["id", "cashier", "payment_method", "total", "created_at"]
    list_filter = ["payment_method", "created_at"]
    inlines = [SaleItemInline]



















































