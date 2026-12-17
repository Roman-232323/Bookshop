from django.contrib import admin

from .models import Author, Book, Category, Genre, Publisher

admin.site.register([Author, Genre, Publisher])


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "year", "age", "price", "stock", "is_active")
    list_editable = ("price", "stock", "is_active")
    list_filter = ("is_active", "category", "age", "genre", "year")
    search_fields = ("name", "description", "authors__name")
    filter_horizontal = ("authors",)
    prepopulated_fields = {"slug": ("name",)}
    list_select_related = ("category",)
