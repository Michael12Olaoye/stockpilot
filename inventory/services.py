from django.db import transaction

from .models import Product, StockMovement


class StockError(Exception):
    pass


def _apply(product, delta, kind, user, note, sale):
    before = product.quantity
    after = before + delta
    if after < 0:
        raise StockError(f"Only {before} of {product.name} left.")
    product.quantity = after
    product.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.create(
        product=product,
        kind=kind,
        quantity_change=delta,
        quantity_before=before,
        quantity_after=after,
        note=note,
        sale=sale,
        created_by=user,
    )
    return product


@transaction.atomic
def change_stock(product_id, delta, kind, user=None, note="", sale=None):
    if delta == 0:
        raise StockError("Quantity must not be zero.")
    product = Product.objects.select_for_update().get(pk=product_id)
    return _apply(product, delta, kind, user, note, sale)


@transaction.atomic
def set_stock(product_id, counted, user=None, note=""):
    product = Product.objects.select_for_update().get(pk=product_id)
    delta = counted - product.quantity
    if delta == 0:
        raise StockError("Stock already matches that count.")
    return _apply(product, delta, StockMovement.Kind.ADJUSTMENT, user, note, None)