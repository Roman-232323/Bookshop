from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.factories import make_book

from accounts.models import User
from catalog.models import Category, Book

from .models import Order

ORDER_DATA = {"full_name": "Анна Смирнова", "phone": "+7 913 000-00-00", "address": "Новосибирск"}


class CheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Проза", slug="prose")
        cls.product = make_book(
            category=category, name="Мастер и Маргарита", slug="novel", price=Decimal("10000"), stock=5
        )
        cls.buyer = User.objects.create_user("anna", password="test-pass-123")
        cls.other = User.objects.create_user("boris", password="test-pass-123")

    def add_to_cart(self, quantity):
        return self.client.post(
            reverse("cart:add", args=[self.product.pk]), {"quantity": quantity}
        )

    def test_cart_quantity_is_limited_by_stock(self):
        self.add_to_cart(3)
        self.add_to_cart(3)
        self.assertEqual(self.client.session["cart"], {str(self.product.pk): 5})

    def test_checkout_requires_login(self):
        self.add_to_cart(1)
        response = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('orders:checkout')}"
        )

    def test_checkout_creates_order_and_decreases_stock(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(2)
        response = self.client.post(reverse("orders:checkout"), ORDER_DATA)

        order = Order.objects.get(user=self.buyer)
        self.assertRedirects(response, order.get_absolute_url())
        self.assertEqual(order.total_price, Decimal("20000"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.client.session["cart"], {})

    def test_order_keeps_price_at_purchase_time(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(1)
        self.client.post(reverse("orders:checkout"), ORDER_DATA)
        Book.objects.filter(pk=self.product.pk).update(price=Decimal("15000"))
        order = Order.objects.get(user=self.buyer)
        self.assertEqual(order.items.get().price, Decimal("10000"))

    def test_out_of_stock_rolls_back_everything(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(4)
        Book.objects.filter(pk=self.product.pk).update(stock=2)
        response = self.client.post(reverse("orders:checkout"), ORDER_DATA)

        self.assertRedirects(response, reverse("cart:detail"))
        self.assertFalse(Order.objects.exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 2)

    def test_cancel_returns_stock(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(2)
        self.client.post(reverse("orders:checkout"), ORDER_DATA)
        order = Order.objects.get(user=self.buyer)
        self.client.post(reverse("orders:cancel", args=[order.pk]))

        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.stock, 5)

    def test_foreign_order_is_not_visible(self):
        order = Order.objects.create(user=self.buyer, **ORDER_DATA)
        self.client.force_login(self.other)
        response = self.client.get(order.get_absolute_url())
        self.assertEqual(response.status_code, 404)


    def test_second_cancellation_cannot_restore_stock_twice(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(2)
        self.client.post(reverse("orders:checkout"), ORDER_DATA)
        order = Order.objects.get()
        for _ in range(2):
            self.client.post(reverse("orders:cancel", args=[order.pk]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)

    def test_later_line_failure_rolls_back_first_line(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(2)
        second = make_book(
            category=self.product.category, name="Ящик", slug="box", stock=1, price=50
        )
        self.client.post(reverse("cart:add", args=[second.pk]), {"quantity": 1})
        Book.objects.filter(pk=second.pk).update(stock=0)
        self.client.post(reverse("orders:checkout"), ORDER_DATA)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertFalse(Order.objects.exists())
        self.assertEqual(len(self.client.session["cart"]), 2)

    def test_other_buyer_cannot_cancel(self):
        order = Order.objects.create(user=self.buyer, **ORDER_DATA)
        self.client.force_login(self.other)
        response = self.client.post(reverse("orders:cancel", args=[order.pk]))
        self.assertEqual(response.status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.NEW)


    def test_guest_cart_survives_login_until_checkout(self):
        self.add_to_cart(2)
        self.assertContains(self.client.get("/cart/"), "Оформить заказ")
        response = self.client.post(reverse("login"), {
            "username": "anna", "password": "test-pass-123", "next": "/orders/checkout/",
        }, follow=True)
        self.assertContains(response, "Подтвердить заказ")
        self.assertEqual(response.context["total"], Decimal("20000"))
        self.client.post(reverse("orders:checkout"), ORDER_DATA)
        self.assertContains(self.client.get(reverse("orders:list")), Order.objects.get().get_absolute_url())
