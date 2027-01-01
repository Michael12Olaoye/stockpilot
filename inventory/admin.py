from django.contrib import admin
from .models import Category, Product, Profile, Sale, SaleItem 
from .models import Category, Product, Profile, Sale, SaleItem, StockMovement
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

    def get_readonly_fields(self, request, obj=None):
        return ["quantity"] if obj else []

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change and obj.quantity > 0:
            StockMovement.objects.create(
                product=obj,
                kind=StockMovement.Kind.OPENING,
                quantity_change=obj.quantity,
                quantity_before=0,
                quantity_after=obj.quantity,
                note="Opening stock",
                created_by=request.user,
            )


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ["created_at", "product", "kind", "quantity_change", "quantity_after", "created_by"]
    list_filter = ["kind"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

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



















































