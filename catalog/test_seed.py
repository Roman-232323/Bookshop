from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from accounts.models import User
from .models import Book


class DemoTests(TestCase):
    def test_seed_twice_preserves_inventory_and_users(self):
        call_command("seed_demo", stdout=StringIO())
        Book.objects.update(stock=7)
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Book.objects.count(), 20)
        self.assertFalse(Book.objects.exclude(stock=7).exists())
        self.assertEqual(User.objects.count(), 2)
        self.assertEqual(Book.objects.get(name="Двенадцать стульев").authors.count(), 2)
        manager = User.objects.get(username="manager")
        self.assertTrue(manager.is_staff)
        self.assertTrue(manager.has_perm("catalog.change_book"))
        self.assertFalse(manager.has_perm("accounts.change_user"))
