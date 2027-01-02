from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from .models import Sale, SaleItem

MONEY = DecimalField(max_digits=14, decimal_places=2)
REVENUE = ExpressionWrapper(F("unit_price") * F("quantity"), output_field=MONEY)
PROFIT = ExpressionWrapper(
    (F("unit_price") - F("unit_cost")) * F("quantity"), output_field=MONEY
)


def day_bounds(day):
    """Start of `day` (inclusive) and start of the next day, in local time."""
    start = timezone.make_aware(datetime.combine(day, time.min))
    return start, start + timedelta(days=1)


def sales_summary(start, end):
    sales = Sale.objects.filter(
        status=Sale.Status.COMPLETED, created_at__gte=start, created_at__lt=end
    )
    totals = sales.aggregate(revenue=Sum("total"), count=Count("id"))
    lines = SaleItem.objects.filter(sale__in=sales).aggregate(
        profit=Sum(PROFIT), items=Sum("quantity")
    )
    return {
        "revenue": totals["revenue"] or Decimal("0"),
        "count": totals["count"],
        "profit": lines["profit"] or Decimal("0"),
        "items": lines["items"] or 0,
    }


def daily_sales(days=7):
    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    start, _ = day_bounds(first)
    rows = (
        Sale.objects.filter(status=Sale.Status.COMPLETED, created_at__gte=start)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Sum("total"))
        .order_by("day")
    )
    by_day = {row["day"]: row["total"] for row in rows}
    labels, values = [], []
    for i in range(days):
        d = first + timedelta(days=i)
        labels.append(d.strftime("%a %d"))
        values.append(float(by_day.get(d, 0)))
    return labels, values


def top_products(start, end, limit=5):
    return (
        SaleItem.objects.filter(
            sale__status=Sale.Status.COMPLETED,
            sale__created_at__gte=start,
            sale__created_at__lt=end,
        )
        .annotate(name=F("product__name"))
        .values("product_id", "name")
        .annotate(units=Sum("quantity"), revenue=Sum(REVENUE))
        .order_by("-units")[:limit]
    )