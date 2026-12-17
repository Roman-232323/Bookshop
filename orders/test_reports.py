from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from accounts.roles import manager_group
from catalog.factories import make_book
from catalog.models import Category
from .models import Order, OrderItem


class ReportTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("manager", is_staff=True)
        self.manager.groups.add(manager_group())
        self.reader = User.objects.create_user("buyer")
        self.client.force_login(self.manager)
        self.category = Category.objects.create(name="Проза", slug="prose")
        self.book = make_book(category=self.category, name="Мы", slug="we", price=500)

    def sale(self, status="done", days=0, book=None, price="12.50"):
        order = Order.objects.create(user=self.reader, status=status)
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(days=days))
        OrderItem.objects.create(order=order, product=book or self.book, price=price, quantity=2)

    def test_denies_visitors_buyers_and_unrelated_staff(self):
        self.client.logout()
        self.assertEqual(self.client.get("/reports/").status_code, 403)
        for staff in [False, True]:
            self.reader.is_staff = staff
            self.reader.save()
            self.client.force_login(self.reader)
            self.assertEqual(self.client.get("/reports/?format=csv").status_code, 403)

    def test_superuser_and_empty_period(self):
        self.reader.is_superuser = True
        self.reader.save()
        self.client.force_login(self.reader)
        self.assertContains(self.client.get("/reports/"), "Продаж нет")

    def test_last_thirty_days_and_cancelled(self):
        self.sale(days=29)
        self.sale(days=30)
        self.sale()
        self.sale(status="cancelled")
        data = self.client.get("/reports/").context
        self.assertEqual(data["total"], Decimal("50.00"))
        self.assertEqual(len(data["daily"]), 2)
        self.assertEqual(dict(data["statuses"]), {"Выполнен": 2, "Отменён": 1})
        self.assertEqual(data["top"][0]["revenue"], 50)

    def test_day_inclusive_and_top_ten(self):
        today = timezone.localdate().isoformat()
        self.sale(days=1, price=999)
        for i in range(11):
            book = make_book(category=self.category, name=str(i), slug=f"b{i}", price=1)
            self.sale(book=book, price=i + 1)
        data = self.client.get("/reports/", {"start": today, "end": today}).context
        self.assertEqual(len(data["top"]), 10)
        self.assertEqual(data["top"][0]["revenue"], 22)
        self.assertEqual(data["total"], 132)

    def test_invalid_period(self):
        for start in ["не дата", "2026-03-01", ""]:
            response = self.client.get("/reports/", {"start": start, "end": "2026-01-01"})
            self.assertContains(response, "Проверьте даты")


    def test_csv_uses_same_period_and_sale_prices(self):
        self.sale(days=1, price=800)
        self.sale()
        self.sale(status="cancelled")
        today = timezone.localdate().isoformat()
        response = self.client.get("/reports/", {"start": today, "end": today, "format": "csv"})
        self.assertIn("text/csv", response["Content-Type"])
        text = response.content.decode("utf-8-sig")
        self.assertIn(f"По дням;{today};25.00;", text)
        self.assertIn("По статусам;Отменён;;1", text)
        self.assertIn("Топ-10;Мы;25.00;", text)
        self.assertNotIn("1600", text)
