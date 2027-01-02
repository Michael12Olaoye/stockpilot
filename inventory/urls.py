from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("products/", views.product_list, name="product_list"),
    path("products/add/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("sales/new/", views.sale_create, name="sale_create"),
    path("sales/checkout/", views.checkout, name="checkout"),
    path("sales/<int:pk>/receipt/", views.sale_receipt, name="sale_receipt"),
    path("stock/", views.stock_history, name="stock_history"),
    path("stock/adjust/", views.stock_adjust, name="stock_adjust"),
    path("sales/", views.sale_list, name="sale_list"),
    path("sales/<int:pk>/void/", views.sale_void, name="sale_void"),
]