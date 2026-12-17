import csv
from datetime import timedelta

from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from config.forms import BootstrapFormMixin
from .models import Order, OrderItem


def can_report(user):
    return user.is_active and (
        user.is_superuser or user.groups.filter(name="Менеджеры").exists()
    )


def permissions(request):
    return {"can_report": can_report(request.user)}


class PeriodForm(BootstrapFormMixin, forms.Form):
    start = forms.DateField(label="С", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    end = forms.DateField(label="По", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            raise forms.ValidationError("Начало периода не может быть позже окончания.")
        return data


def sales_report(start, end):
    orders = Order.objects.filter(created_at__date__range=(start, end))
    counts = orders.order_by().values("status").annotate(count=Count("pk")).order_by("status")
    lines = OrderItem.objects.filter(order__in=orders.exclude(status=Order.Status.CANCELLED))
    amount = F("price") * F("quantity")
    daily = (
        lines.annotate(day=TruncDate("order__created_at"))
        .values("day").annotate(revenue=Sum(amount)).order_by("day")
    )
    top = (
        lines.values("product_id", "product__name")
        .annotate(revenue=Sum(amount)).order_by("-revenue", "product_id")[:10]
    )
    return {
        "daily": daily,
        "top": top,
        "statuses": [(Order.Status(row["status"]).label, row["count"]) for row in counts],
        "total": lines.aggregate(total=Sum(amount, default=0))["total"],
    }


def sales_csv(data, start, end):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="sales-{start}-{end}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";")
    writer.writerow(["Раздел", "Дата или название", "Выручка, руб.", "Заказов"])
    writer.writerow(["Всего", f"{start} / {end}", f"{data['total']:.2f}", ""])
    for row in data["daily"]:
        writer.writerow(["По дням", row["day"], f"{row['revenue']:.2f}", ""])
    for label, count in data["statuses"]:
        writer.writerow(["По статусам", label, "", count])
    for row in data["top"]:
        title = row["product__name"]
        if title.lstrip().startswith(("=", "+", "-", "@")):
            title = "'" + title
        writer.writerow(["Топ-10", title, f"{row['revenue']:.2f}", ""])
    return response


def reports(request):
    if not can_report(request.user):
        raise PermissionDenied
    today = timezone.localdate()
    period = {"start": today - timedelta(days=29), "end": today}
    if "start" in request.GET or "end" in request.GET:
        period = request.GET
    form = PeriodForm(period)
    context = {"form": form}
    if form.is_valid():
        data = sales_report(**form.cleaned_data)
        if request.GET.get("format") == "csv":
            return sales_csv(data, **form.cleaned_data)
        context.update(data)
    return render(request, "orders/reports.html", context)
