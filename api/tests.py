from datetime import date
from io import BytesIO, StringIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from catalog.models import Book
from orders.models import Order


class ShopTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.buyer = User.objects.get(username="buyer")
        cls.manager = User.objects.get(username="manager")
        cls.book = Book.objects.exclude(age=18).filter(stock__gte=2).first()
        cls.adult = Book.objects.filter(age=18, stock__gt=0).first()

    def setUp(self):
        self.client.force_authenticate(self.buyer)

    def checkout(self, *rows):
        return self.client.post("/api/orders/", {
            "items": list(rows) or [{"product_id": self.book.pk, "quantity": 2, "price": 0}],
            "full_name": "Иван", "phone": "123", "address": "Дом 1", "total": 0,
        }, format="json")

    def change(self, pk, status):
        return self.client.patch(f"/api/manager/orders/{pk}/", {"status": status}, format="json")

    def test_seed_twice(self):
        size = Book.objects.count()
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(size, Book.objects.count())
        self.assertGreaterEqual(size, 20)

    def test_public_search(self):
        self.client.force_authenticate(None)
        data = self.client.get("/api/catalog/products/", {"search": "МаСтЕр"}).json()
        self.assertIn("Мастер и Маргарита", [b["name"] for b in data["results"]])

    def test_filters(self):
        book = self.book
        response = self.client.get("/api/catalog/products/", {
            "genre": book.genre_id, "author": book.authors.first().pk, "year": book.year})
        self.assertIn(book.pk, [b["id"] for b in response.json()["results"]])

    def test_register(self):
        data = self.client.post("/api/auth/register/", {
            "username": "fresh", "password": "BirdRiver777!", "is_manager": True})
        self.assertEqual(data.status_code, 201)
        self.assertFalse(data.json()["is_manager"])

    def test_login(self):
        self.client.force_authenticate(None)
        pair = self.client.post("/api/auth/token/", {"username": "manager", "password": "Manager-2026!"}).json()
        new = self.client.post("/api/auth/token/refresh/", {"refresh": pair["refresh"]}).json()
        profile = self.client.get("/api/auth/me/", HTTP_AUTHORIZATION="Bearer " + new["access"])
        self.assertTrue(profile.json()["is_manager"])

    def test_guest(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.checkout().status_code, 401)

    def test_forbidden(self):
        for path in ["orders/", "books/", "reports/", "reports/csv/"]:
            self.assertEqual(self.client.get("/api/manager/" + path).status_code, 403)

    def test_staff_is_not_manager(self):
        self.buyer.is_staff = True
        self.assertEqual(self.client.get("/api/manager/reports/").status_code, 403)

    def test_superuser(self):
        self.buyer.is_superuser = True
        self.assertEqual(self.client.get("/api/manager/reports/").status_code, 200)

    def test_server_price(self):
        response = self.checkout()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["total"], float(self.book.price * 2))

    def test_private(self):
        pk = self.checkout().json()["id"]
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.client.get(f"/api/orders/{pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/orders/{pk}/cancel/").status_code, 404)

    def test_age_rollback(self):
        stock = self.book.stock
        for birth in [None, timezone.localdate(), date(timezone.localdate().year-17, 1, 1)]:
            self.buyer.birth_date = birth
            response = self.checkout({"product_id": self.book.id, "quantity": 1},
                                     {"product_id": self.adult.id, "quantity": 1})
            self.assertEqual(response.status_code, 400)
            self.assertIn("18", str(response.data))
            self.assertFalse(Order.objects.exists())
            self.book.refresh_from_db()
            self.assertEqual(stock, self.book.stock)

    def test_adult(self):
        self.assertEqual(self.checkout({"product_id": self.adult.id, "quantity": 1}).status_code, 201)

    def test_stock(self):
        response = self.checkout({"product_id": self.book.id, "quantity": self.book.stock + 1})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_duplicate(self):
        row = {"product_id": self.book.id, "quantity": 1}
        self.assertEqual(self.checkout(row, row).status_code, 400)

    def test_cancel_once(self):
        stock = self.book.stock
        url = f'/api/orders/{self.checkout().json()["id"]}/cancel/'
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 400)
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, stock)

    def test_transitions(self):
        pk = self.checkout().json()["id"]
        self.client.force_authenticate(self.manager)
        self.assertEqual(self.change(pk, "done").status_code, 400)
        for status in ["confirmed", "shipped", "done"]:
            self.assertEqual(self.change(pk, status).status_code, 200)
        self.assertEqual(self.change(pk, "cancelled").status_code, 400)

    def test_reports(self):
        pk = self.checkout().json()["id"]
        self.checkout()
        self.client.force_authenticate(self.manager)
        self.change(pk, "cancelled")
        url = "/api/manager/reports/"
        data = self.client.get(url).json()
        self.assertEqual(data["total"], float(2 * self.book.price))
        self.assertEqual(data["top"][0]["revenue"], data["daily"][0]["revenue"])
        self.assertEqual(len(data["statuses"]), 2)
        self.assertIn("text/csv", self.client.get(url+"csv/")["Content-Type"])
        self.assertEqual(self.client.get(url+"?date_from=2025-02-01&date_to=2025-01-01").status_code, 400)

    def test_hide(self):
        self.client.force_authenticate(self.manager)
        url = f"/api/manager/books/{self.book.id}/"
        self.assertEqual(self.client.patch(url, {"is_active": False}, format="json").status_code, 200)
        self.assertEqual(self.client.get(f"/api/catalog/products/{self.book.id}/").status_code, 404)

    def test_book_with_image(self):
        self.client.force_authenticate(self.manager)
        url = "/api/manager/books/"
        image = BytesIO()
        Image.new("RGB", (4, 6), color="green").save(image, format="PNG")
        image.name = "cover.png"
        image.seek(0)
        book = self.book
        with TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            creation = self.client.post(url, {
                "name": "Издание с обложкой", "authors": [book.authors.first().pk],
                "category": book.category_id, "genre": book.genre_id,
                "publisher": book.publisher_id, "age": 12, "year": 2024,
                "price": "192.56", "stock": 10, "image": image,
            }, format="multipart")
            self.assertEqual(creation.status_code, 201, creation.data)
            self.assertIn("/media/products/", creation.json()["image"])
            detail = url + str(creation.json()["id"]) + "/"
            self.assertEqual(self.client.patch(detail, {"price": "216.25"}).json()["price"], 216.25)
            self.assertEqual(self.client.delete(detail).status_code, 204)

    def test_cors_preflight(self):
        origin = "http://localhost:5173"
        result = self.client.options("/api/orders/", HTTP_ORIGIN=origin,
                                     HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST")
        self.assertEqual(result["Access-Control-Allow-Origin"], origin)
