from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import Author, Book, Category, Genre, Publisher


# Раздел, жанр, издание, авторы, год, возраст, цена и остаток демонстрационного издания.
BOOKS = [
    ("Проза", "Роман", "Мастер и Маргарита", "Михаил Булгаков", 2024, 16, 740, 12),
    ("Проза", "Роман", "Идиот", "Фёдор Достоевский", 2023, 16, 650, 6),
    ("Проза", "Роман", "Анна Каренина", "Лев Толстой", 2022, 16, 910, 4),
    ("Проза", "Роман", "Двенадцать стульев", "Илья Ильф|Евгений Петров", 2025, 12, 530, 7),
    ("Проза", "Роман", "Золотой телёнок", "Илья Ильф|Евгений Петров", 2024, 12, 620, 5),
    ("Проза", "Повесть", "Собачье сердце", "Михаил Булгаков", 2025, 16, 430, 0),
    ("Фантастика", "Фантастика", "Пикник на обочине", "Аркадий Стругацкий|Борис Стругацкий", 2024, 16, 790, 8),
    ("Фантастика", "Антиутопия", "1984", "Джордж Оруэлл", 2025, 18, 580, 9),
    ("Фантастика", "Антиутопия", "Мы", "Евгений Замятин", 2022, 16, 440, 2),
    ("Фантастика", "Фантастика", "Человек-невидимка", "Герберт Уэллс", 2023, 12, 370, 5),
    ("Фантастика", "Фантастика", "Машина времени", "Герберт Уэллс", 2024, 12, 410, 11),
    ("Детям", "Сказка", "Снежная королева", "Ганс Христиан Андерсен", 2025, 0, 680, 6),
    ("Детям", "Сказка", "Руслан и Людмила", "Александр Пушкин", 2023, 6, 540, 4),
    ("Детям", "Сказка", "Щелкунчик", "Эрнст Гофман", 2024, 6, 820, 8),
    ("Детям", "Приключения", "Остров сокровищ", "Роберт Стивенсон", 2022, 12, 630, 3),
    ("Поэзия", "Стихи", "Стихотворения", "Марина Цветаева", 2022, 12, 330, 5),
    ("Поэзия", "Стихи", "Вечер", "Анна Ахматова", 2024, 12, 390, 8),
    ("Поэзия", "Поэма", "Мцыри", "Михаил Лермонтов", 2023, 12, 340, 9),
    ("Поэзия", "Роман в стихах", "Евгений Онегин", "Александр Пушкин", 2025, 12, 610, 3),
    ("Проза", "Роман", "Портрет Дориана Грея", "Оскар Уайльд", 2024, 18, 720, 4),
]

SECTIONS = {"Проза": "prose", "Детям": "kids", "Поэзия": "poetry", "Фантастика": "fiction"}


class Command(BaseCommand):
    help = "Создаёт недостающие книги, сохраняя актуальные цены и остатки"

    @transaction.atomic
    def handle(self, *args, **options):
        for number, row in enumerate(BOOKS, 1):
            section, genre_name, title, names, year, age, price, stock = row
            category, _ = Category.objects.get_or_create(
                slug=SECTIONS[section], defaults={"name": section}
            )
            genre, _ = Genre.objects.get_or_create(name=genre_name)
            publisher, _ = Publisher.objects.get_or_create(
                name="Север" if year % 2 else "Лист"
            )
            book, created = Book.objects.get_or_create(
                slug=f"edition-{number}",
                defaults=dict(
                    name=title, category=category, genre=genre, publisher=publisher,
                    year=year, age=age, stock=stock, price=price,
                    description=f"{genre_name}. {names.replace('|', ', ')}. "
                                f"Издательство «{publisher}», {year} год.",
                ),
            )
            if created:
                book.authors.set(Author.objects.get_or_create(name=n)[0] for n in names.split("|"))
        self.stdout.write(f"Книг в каталоге: {Book.objects.count()}")
