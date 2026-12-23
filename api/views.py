from datetime import timedelta

from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from rest_framework import generics, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Author, Book, Category, Genre, Publisher
from orders.models import Order
from orders.reports import can_report, sales_csv, sales_report
from orders.services import cancel_order
from .serializers import (
    BookSerializer, CheckoutSerializer, OrderSerializer, PeriodSerializer,
    ProfileSerializer, RegistrationSerializer,
)


class IsManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and can_report(request.user)


class Register(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    serializer_class = RegistrationSerializer


class Profile(generics.RetrieveUpdateAPIView):
    http_method_names = ["get", "patch", "head", "options"]
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user


class References(APIView):
    permission_classes = [permissions.AllowAny]
    section = None

    def get(self, request):
        models = dict(genres=Genre, authors=Author, categories=Category, publishers=Publisher)
        if self.section:
            return Response(models[self.section].objects.values("id", "name"))
        data = {key: model.objects.values("id", "name") for key, model in models.items()}
        data["years"] = Book.objects.filter(is_active=True).order_by("-year").values_list("year", flat=True).distinct()
        return Response(data)


class Pages(PageNumberPagination):
    page_size = 12


class CatalogMixin:
    serializer_class = BookSerializer
    pagination_class = Pages
    manager = False
    lookup_value_regex = "[0-9]{1,18}"

    def get_queryset(self):
        books = Book.objects.select_related("category", "genre", "publisher").prefetch_related("authors")
        if not self.manager:
            books = books.filter(is_active=True)
        if self.detail:
            return books
        params = self.request.query_params
        search = params.get("search", "").strip().lower()
        if search:
            books = books.filter(search_index__contains=search)
        for key, field in dict(genre="genre_id", author="authors__id", year="year", category="category_id").items():
            value = params.get(key)
            if value:
                if not value.isdecimal() or len(value) > 18:
                    raise ValidationError({key: "Ожидается число."})
                books = books.filter(**{field: int(value)})
        order = params.get("ordering", "id")
        if order.removeprefix("-") not in ("price", "year", "name", "id", "created_at"):
            raise ValidationError({"ordering": "Недопустимая сортировка."})
        return books.order_by(order, "id")


class Products(CatalogMixin, viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.AllowAny]


class ManagerBooks(CatalogMixin, viewsets.ModelViewSet):
    permission_classes = [IsManager]
    manager = True

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ValidationError({"detail": "Книга есть в заказах. Снимите её с продажи."}) from exc


class Orders(viewsets.ReadOnlyModelViewSet):
    serializer_class = OrderSerializer
    lookup_value_regex = "[0-9]{1,18}"

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related("items__product")

    def create(self, request):
        form = CheckoutSerializer(data=request.data, context={"request": request})
        form.is_valid(raise_exception=True)
        return Response(OrderSerializer(form.save()).data, status=201)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        order = self.get_object()
        if not cancel_order(order):
            raise ValidationError({"detail": "Можно отменить только новый заказ."})
        return Response(self.get_serializer(order).data)


class ManagerOrders(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsManager]
    serializer_class = OrderSerializer
    lookup_value_regex = "[0-9]{1,18}"
    transitions = {"new": "confirmed", "confirmed": "shipped", "shipped": "done"}

    def get_queryset(self):
        orders = Order.objects.prefetch_related("items__product")
        status = self.request.query_params.get("status")
        if self.detail:
            return orders.select_for_update() if self.request.method == "PATCH" else orders
        if status and status not in Order.Status.values:
            raise ValidationError({"status": "Неизвестный статус."})
        return orders.filter(status=status) if status else orders

    @transaction.atomic
    def partial_update(self, request, pk=None):
        order = self.get_object()
        target = request.data.get("status")
        if target == Order.Status.CANCELLED:
            if cancel_order(order, manager=True):
                return Response(self.get_serializer(order).data)
        elif target and self.transitions.get(order.status) == target:
            order.status = target
            order.save(update_fields=["status", "updated_at"])
            return Response(self.get_serializer(order).data)
        raise ValidationError({"status": "Такой переход статуса невозможен."})


class Report(APIView):
    permission_classes = [IsManager]
    csv = False

    def get(self, request):
        query = PeriodSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        end = query.validated_data.get("date_to", timezone.localdate())
        start = query.validated_data.get("date_from") or end - timedelta(days=min(29, end.toordinal()-1))
        if start > end:
            raise ValidationError({"date_from": "Начало периода позже окончания."})
        data = sales_report(start, end)
        if self.csv:
            return sales_csv(data, start, end)
        return Response(dict(data, date_from=start, date_to=end))
