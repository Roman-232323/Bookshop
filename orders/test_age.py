from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from catalog.factories import make_book
from catalog.models import Category
from .models import Order
from .tests import ORDER_DATA


class AdultBooksTests(TestCase):
    def setUp(self):
        self.buyer = User.objects.create_user("reader")
        self.client.force_login(self.buyer)
        category = Category.objects.create(name="Проза", slug="prose")
        self.book = make_book(category=category, name="1984", slug="1984", age=18, price=550, stock=2)
        self.client.post(reverse("cart:add", args=[self.book.pk]), {"quantity": 1})

    def checkout(self, born=None):
        self.buyer.birth_date = born
        self.buyer.save()
        with patch("accounts.models.timezone.localdate", return_value=date(2026, 5, 1)):
            return self.client.post(reverse("orders:checkout"), ORDER_DATA, follow=True)

    def test_missing_date(self):
        self.assertContains(self.checkout(), "укажите дату рождения")
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.client.session["cart"], {str(self.book.pk): 1})

    def test_day_before_birthday(self):
        self.assertContains(self.checkout(date(2008, 5, 2)), "только с 18 лет")
        self.assertFalse(Order.objects.exists())
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 2)

    def test_eighteenth_birthday(self):
        self.assertContains(self.checkout(date(2008, 5, 1)), "оформлен")
        self.assertEqual(Order.objects.get().total_price, 550)
