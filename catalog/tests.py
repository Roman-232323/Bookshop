from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from catalog.factories import make_book

from .models import Category


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.prose = Category.objects.create(name="Проза", slug="prose")
        cls.poetry = Category.objects.create(name="Поэзия", slug="poetry")
        cls.novel = make_book(
            category=cls.prose, name="Мастер и Маргарита", slug="novel-27",
            price=Decimal("21990"), stock=5,
        )
        cls.poem = make_book(
            category=cls.poetry, name="Мцыри", slug="poem-1tb",
            price=Decimal("7490"), stock=0,
        )
        cls.hidden = make_book(
            category=cls.prose, name="Снятый с продажи роман", slug="hidden",
            price=Decimal("1000"), is_active=False,
        )

    def test_inactive_product_is_hidden(self):
        response = self.client.get(reverse("catalog:product_list"))
        self.assertContains(response, self.novel.name)
        self.assertNotContains(response, self.hidden.name)
        response = self.client.get(self.hidden.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_category_filter(self):
        response = self.client.get(self.poetry.get_absolute_url())
        self.assertContains(response, self.poem.name)
        self.assertNotContains(response, self.novel.name)

    def test_search_ignores_case(self):
        response = self.client.get(reverse("catalog:product_list"), {"q": "МАСТЕР"})
        self.assertContains(response, self.novel.name)
        self.assertNotContains(response, self.poem.name)

    def test_product_page_shows_stock(self):
        response = self.client.get(self.poem.get_absolute_url())
        self.assertContains(response, "Нет в наличии")

    def test_pagination(self):
        for number in range(10):
            make_book(
                category=self.poetry, name=f"Сборник {number}", slug=f"collection-{number}",
                price=Decimal("500"),
            )
        response = self.client.get(reverse("catalog:product_list"), {"page": 2})
        self.assertEqual(response.context["page"].number, 2)
        self.assertEqual(len(response.context["page"].object_list), 4)

    def test_price_must_be_positive(self):
        with self.assertRaises(IntegrityError):
            make_book(
                category=self.poetry, name="Бесплатно", slug="free", price=Decimal("0")
            )


    def test_unknown_sort_and_page_use_defaults(self):
        page = self.client.get("/", {"sort": "password", "page": "abc"}).context
        self.assertEqual(page["sort"], "name")
        self.assertEqual(page["page"].number, 1)

    def test_sort_by_price(self):
        response = self.client.get("/", {"sort": "cheap", "page": "999"})
        self.assertEqual(list(response.context["page"]), [self.poem, self.novel])


    def test_book_filters_combined(self):
        from .models import Author

        writer = Author.objects.create(name="Кретов")
        self.novel.authors.add(writer)
        url = self.prose.get_absolute_url()
        params = {"author": writer.pk, "year": 2024, "q": "КРЕТОВ"}
        self.assertEqual(list(self.client.get(url, params).context["page"]), [self.novel])
        params["year"] = 2023
        self.assertFalse(list(self.client.get(url, params).context["page"]))
