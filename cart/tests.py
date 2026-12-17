from django.test import TestCase

from catalog.factories import make_book
from django.urls import reverse

from catalog.models import Category, Book


class CartTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Тест", slug="test")
        self.product = make_book(
            category=category, name="Товар", slug="item", price=100, stock=3
        )
        self.add = reverse("cart:add", args=[self.product.pk])

    def test_only_post_and_positive_quantity(self):
        self.assertEqual(self.client.get(self.add).status_code, 405)
        self.client.post(self.add, {"quantity": -2})
        self.assertNotIn("cart", self.client.session)

    def test_replace_and_remove(self):
        self.client.post(self.add, {"quantity": 3})
        self.client.post(self.add, {"quantity": 2, "replace": "True"})
        self.assertEqual(self.client.get("/cart/").context["total"], 200)
        self.client.post(reverse("cart:remove", args=[self.product.pk]))
        self.assertEqual(self.client.session["cart"], {})

    def test_hidden_product_removed_from_session(self):
        self.client.post(self.add, {"quantity": 1})
        Book.objects.update(is_active=False)
        self.assertContains(self.client.get("/cart/"), "Корзина пуста")
        self.assertEqual(self.client.session["cart"], {})
