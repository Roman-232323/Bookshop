from io import BytesIO

from django.conf import settings

from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from catalog.factories import make_book
from PIL import Image

from .models import Category


class PhotoTests(TestCase):
    def test_bad_image_rejected(self):
        with self.assertRaises(forms.ValidationError):
            forms.ImageField().clean(SimpleUploadedFile("fake.png", b"text"))

    def test_photos_with_equal_names_have_different_urls(self):
        category = Category.objects.create(name="Фото", slug="photo")
        with self.settings(STORAGES={**settings.STORAGES, "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"}}):
            urls = []
            for name in ("first", "second"):
                buffer = BytesIO()
                Image.new("RGB", (4, 4)).save(buffer, format="PNG")
                upload = SimpleUploadedFile("photo.png", buffer.getvalue())
                product = make_book(
                    name=name, slug=name, category=category, price=1,
                    image=forms.ImageField().clean(upload),
                )
                urls.append(product.image.url)
                self.assertContains(self.client.get(product.get_absolute_url()), product.image.url)
                self.assertContains(self.client.get("/"), product.image.url)
            self.assertNotEqual(*urls)
