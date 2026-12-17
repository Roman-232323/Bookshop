from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import Book

from .models import Order, OrderItem


class CheckoutError(Exception):
    """Заказ не может быть оформлен."""


class OutOfStockError(CheckoutError):
    """Товара на складе меньше, чем в корзине."""


@transaction.atomic
def place_order(user, order_form, cart_lines):
    """Создаёт заказ из строк корзины и списывает товар со склада.

    Всё выполняется в одной транзакции: если какого-то товара не хватает,
    не сохранится ни заказ, ни его позиции, ни изменения остатков.
    """
    if not cart_lines:
        raise OutOfStockError("Корзина пуста.")
    product_ids = [line.product.pk for line in cart_lines]
    products = Book.objects.select_for_update().in_bulk(product_ids)

    order = order_form.save(commit=False)
    order.user = user
    order.save()

    for line in cart_lines:
        product = products.get(line.product.pk)
        if not product or not product.is_active or line.quantity < 1:
            raise OutOfStockError("Товар недоступен. Проверьте корзину.")
        if product.age == Book.Age.ADULT and not user.is_adult:
            if not user.birth_date:
                raise CheckoutError("Для покупки книг 18+ укажите дату рождения в профиле.")
            raise CheckoutError(f"Книга «{product.name}» доступна только с 18 лет.")
        if product.stock < line.quantity:
            raise OutOfStockError(
                f"Товара «{product.name}» на складе {product.stock} шт., "
                f"а в корзине {line.quantity}."
            )
        OrderItem.objects.create(
            order=order, product=product, price=product.price, quantity=line.quantity
        )
        updated = Book.objects.filter(pk=product.pk, stock__gte=line.quantity).update(
            stock=F("stock") - line.quantity
        )
        if not updated:
            raise OutOfStockError("Остаток изменился. Проверьте корзину.")

    return order


@transaction.atomic
def cancel_order(order, *, manager=False):
    """Только первая допустимая отмена возвращает товар на склад."""
    allowed = [Order.Status.NEW]
    if manager:
        allowed.append(Order.Status.CONFIRMED)
    changed = Order.objects.filter(pk=order.pk, status__in=allowed).update(
        status=Order.Status.CANCELLED, updated_at=timezone.now()
    )
    if not changed:
        return False
    for item in order.items.all():
        Book.objects.filter(pk=item.product_id).update(stock=F("stock") + item.quantity)
    order.status = Order.Status.CANCELLED
    return True
