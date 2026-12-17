from django.contrib.auth.models import Group, Permission
from django.db.models import Q


def manager_group():
    group, _ = Group.objects.get_or_create(name="Менеджеры")
    group.permissions.set(Permission.objects.filter(
        Q(content_type__app_label="orders",
          codename__in=["view_order", "change_order", "view_orderitem"])
        | Q(content_type__app_label="catalog", codename__in=["view_book", "change_book"])
    ))
    return group
