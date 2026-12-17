from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from accounts.roles import manager_group
from .models import Order


class ManagerTests(TestCase):
    def setUp(self):
        manager = User.objects.create_user("manager", is_staff=True)
        manager.groups.add(manager_group())
        self.client.force_login(manager)
        self.order = Order.objects.create(user=User.objects.create_user("buyer"))

    def test_permissions(self):
        for model in ["accounts_user", "auth_group"]:
            url = reverse(f"admin:{model}_changelist")
            self.assertEqual(self.client.get(url).status_code, 403)
        self.assertContains(self.client.get(reverse("admin:catalog_book_changelist")), "Книги")
        url = reverse("admin:orders_order_change", args=[self.order.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_actions_follow_state_machine(self):
        for action, expected in [
            ("mark_done", "new"), ("mark_confirmed", "confirmed"),
            ("mark_shipped", "shipped"), ("cancel", "shipped"), ("mark_done", "done"),
        ]:
            self.client.post(reverse("admin:orders_order_changelist"), {
                "action": action, "_selected_action": self.order.pk,
            })
            self.order.refresh_from_db()
            self.assertEqual(self.order.status, expected)
