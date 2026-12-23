from uuid import uuid4

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from accounts.models import User
from cart.cart import CartLine
from catalog.models import Book
from orders.forms import OrderForm
from orders.models import Order, OrderItem
from orders.reports import can_report
from orders.services import CheckoutError, place_order


class ProfileSerializer(serializers.ModelSerializer):
    is_manager = serializers.SerializerMethodField()
    is_adult = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "birth_date", "is_manager", "is_adult"]
        read_only_fields = ["username"]

    def get_is_manager(self, user):
        return can_report(user)

    def validate_birth_date(self, value):
        if value and value > timezone.localdate():
            raise serializers.ValidationError("Дата рождения не может быть в будущем.")
        return value


class RegistrationSerializer(ProfileSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8)

    class Meta(ProfileSerializer.Meta):
        fields = ProfileSerializer.Meta.fields + ["password"]
        read_only_fields = []

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], User(username=attrs["username"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class BookSerializer(serializers.ModelSerializer):
    author_names = serializers.SlugRelatedField(source="authors", many=True, read_only=True, slug_field="name")
    genre_name = serializers.CharField(source="genre.name", read_only=True)
    publisher_name = serializers.CharField(source="publisher.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Book
        fields = ["id", "name", "description", "authors", "author_names", "category",
                  "category_name", "genre", "genre_name", "publisher", "publisher_name",
                  "year", "age", "stock", "price", "image", "is_active"]

    def create(self, validated_data):
        return super().create(dict(validated_data, slug=uuid4().hex))


class ItemSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="product.name", read_only=True)
    total = serializers.ReadOnlyField()

    class Meta:
        model = OrderItem
        fields = ["product_id", "name", "quantity", "price", "total"]


class OrderSerializer(serializers.ModelSerializer):
    items = ItemSerializer(many=True, read_only=True)
    status_label = serializers.CharField(source="get_status_display")
    total = serializers.ReadOnlyField(source="total_price")

    class Meta:
        model = Order
        fields = ["id", "created_at", "status", "status_label", "items", "total",
                  "full_name", "address", "phone", "comment", "can_be_cancelled"]


class LineInput(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    quantity = serializers.IntegerField(min_value=1, max_value=2147483647)


class CheckoutSerializer(serializers.Serializer):
    items = LineInput(many=True, allow_empty=False, max_length=100)
    full_name = serializers.CharField(max_length=150)
    address = serializers.CharField(max_length=300)
    phone = serializers.CharField(max_length=30)
    comment = serializers.CharField(allow_blank=True, required=False)

    def validate_items(self, items):
        if len({item["product_id"] for item in items}) != len(items):
            raise serializers.ValidationError("Объедините повторяющиеся позиции.")
        return items

    def create(self, validated_data):
        lines = [CartLine(Book(pk=row["product_id"]), row["quantity"])
                 for row in validated_data.pop("items")]
        form = OrderForm(validated_data)
        if not form.is_valid():
            raise serializers.ValidationError(form.errors)
        try:
            return place_order(self.context["request"].user, form, lines)
        except CheckoutError as exc:
            raise serializers.ValidationError({"items": [str(exc)]}) from exc


class PeriodSerializer(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
