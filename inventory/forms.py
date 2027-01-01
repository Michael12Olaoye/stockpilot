from django import forms

from .models import Product


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "name", "category", "barcode", "cost_price", "selling_price",
            "quantity", "reorder_level", "batch_number", "expiry_date",
        ]
        widgets = {
            "expiry_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields.pop("quantity")


class StockAdjustForm(forms.Form):
    KIND_CHOICES = [
        ("received", "Stock received (adds)"),
        ("damaged", "Damaged (removes)"),
        ("expired", "Expired (removes)"),
        ("count", "Stock count (sets exact quantity)"),
    ]
    product = forms.ModelChoiceField(queryset=Product.objects.order_by("name"))
    kind = forms.ChoiceField(choices=KIND_CHOICES, label="Type")
    quantity = forms.IntegerField(min_value=0)
    note = forms.CharField(max_length=200, required=False)

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get("kind")
        quantity = cleaned.get("quantity")
        if kind and quantity is not None and kind != "count" and quantity < 1:
            self.add_error("quantity", "Enter at least 1.")
        return cleaned