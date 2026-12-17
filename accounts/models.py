from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    birth_date = models.DateField("Дата рождения", blank=True, null=True)

    @property
    def is_adult(self):
        born = self.birth_date
        if not born:
            return False
        today = timezone.localdate()
        birthday_ahead = (today.month, today.day) < (born.month, born.day)
        return today.year - born.year - birthday_ahead >= 18
