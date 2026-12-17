from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from catalog.factories import make_book
from django.urls import reverse

from .models import Category, Book


class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.monitors = Category.objects.create(name="Мониторы", slug="monitors")
        cls.storage = Category.objects.create(name="Накопители", slug="storage")
        cls.monitor = make_book(
            category=cls.monitors, name="Монитор 27 дюймов", slug="monitor-27",
            price=Decimal("21990"), stock=5,
        )
        cls.ssd = make_book(
            category=cls.storage, name="SSD 1 ТБ", slug="ssd-1tb",
            price=Decimal("7490"), stock=0,
        )
        cls.hidden = make_book(
            category=cls.monitors, name="Снятый с продажи монитор", slug="hidden",
            price=Decimal("1000"), is_active=False,
        )

    def test_inactive_product_is_hidden(self):
        response = self.client.get(reverse("catalog:product_list"))
        self.assertContains(response, self.monitor.name)
        self.assertNotContains(response, self.hidden.name)
        response = self.client.get(self.hidden.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_category_filter(self):
        response = self.client.get(self.storage.get_absolute_url())
        self.assertContains(response, self.ssd.name)
        self.assertNotContains(response, self.monitor.name)

    def test_search_ignores_case(self):
        response = self.client.get(reverse("catalog:product_list"), {"q": "МОНИТОР"})
        self.assertContains(response, self.monitor.name)
        self.assertNotContains(response, self.ssd.name)

    def test_product_page_shows_stock(self):
        response = self.client.get(self.ssd.get_absolute_url())
        self.assertContains(response, "Нет в наличии")

    def test_pagination(self):
        for number in range(10):
            make_book(
                category=self.storage, name=f"Флешка {number}", slug=f"flash-{number}",
                price=Decimal("500"),
            )
        response = self.client.get(reverse("catalog:product_list"), {"page": 2})
        self.assertEqual(response.context["page"].number, 2)
        self.assertEqual(len(response.context["page"].object_list), 4)

    def test_price_must_be_positive(self):
        with self.assertRaises(IntegrityError):
            make_book(
                category=self.storage, name="Бесплатно", slug="free", price=Decimal("0")
            )


    def test_unknown_sort_and_page_use_defaults(self):
        page = self.client.get("/", {"sort": "password", "page": "abc"}).context
        self.assertEqual(page["sort"], "name")
        self.assertEqual(page["page"].number, 1)

    def test_sort_by_price(self):
        response = self.client.get("/", {"sort": "cheap", "page": "999"})
        self.assertEqual(list(response.context["page"]), [self.ssd, self.monitor])


    def test_book_filters_combined(self):
        from .models import Author

        writer = Author.objects.create(name="Кретов")
        self.monitor.authors.add(writer)
        url = self.monitors.get_absolute_url()
        params = {"author": writer.pk, "year": 2024, "q": "КРЕТОВ"}
        self.assertEqual(list(self.client.get(url, params).context["page"]), [self.monitor])
        params["year"] = 2023
        self.assertFalse(list(self.client.get(url, params).context["page"]))
