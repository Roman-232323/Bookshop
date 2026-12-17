from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from .models import Category, Book

PRODUCTS_PER_PAGE = 8

# значение параметра ?sort= : (поле для order_by, подпись в списке)
SORT_OPTIONS = {
    "name": ("name", "По названию"),
    "cheap": ("price", "Сначала дешёвые"),
    "expensive": ("-price", "Сначала дорогие"),
    "new": ("-created_at", "Сначала новые"),
}


def product_list(request, category_slug=None):
    category = None
    products = Book.objects.filter(is_active=True).select_related("category", "genre", "publisher").prefetch_related("authors")
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        products = products.filter(category=category)

    query = request.GET.get("q", "").strip()
    if query:
        products = products.filter(search_index__contains=query.lower())

    sort = request.GET.get("sort", "name")
    if sort not in SORT_OPTIONS:
        sort = "name"
    products = products.order_by(SORT_OPTIONS[sort][0], "pk")

    page = Paginator(products, PRODUCTS_PER_PAGE).get_page(request.GET.get("page"))

    context = {
        "category": category,
        "page": page,
        "query": query,
        "sort": sort,
        "sort_options": SORT_OPTIONS,
    }
    return render(request, "catalog/product_list.html", context)


def product_detail(request, slug):
    product = get_object_or_404(
        Book.objects.select_related("category", "genre", "publisher").prefetch_related("authors"), slug=slug, is_active=True
    )
    return render(request, "catalog/product_detail.html", {"product": product})
