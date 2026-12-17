from .cart import Cart


def cart(request):
    """Количество товаров в корзине для шапки сайта."""
    return {"cart_count": len(Cart(request))}
