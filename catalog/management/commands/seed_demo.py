from datetime import date

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from accounts.roles import manager_group


class Command(BaseCommand):
    help = "Заполняет локальную базу каталога и создаёт учебные учётные записи"

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_catalog", stdout=self.stdout)
        group = manager_group()
        for login, password in [("buyer", "Reader-2026!"), ("manager", "Manager-2026!")]:
            if not User.objects.filter(username=login).exists():
                user = User.objects.create_user(login, password=password, is_staff=login == "manager")
                if login == "buyer":
                    user.birth_date = date(2000, 5, 8)
                    user.save(update_fields=["birth_date"])
                if user.is_staff:
                    user.groups.add(group)
