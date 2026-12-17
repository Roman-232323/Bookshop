from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class ReaderAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Читатель", {"fields": ("birth_date",)}),)
