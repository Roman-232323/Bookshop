"""Фабрика книг для тестов разных приложений."""
from .models import Book, Genre, Publisher


def make_book(**fields):
    fields.setdefault("year", 2024)
    fields.setdefault("genre", Genre.objects.get_or_create(name="Роман")[0])
    fields.setdefault("publisher", Publisher.objects.get_or_create(name="Лист")[0])
    return Book.objects.create(**fields)
