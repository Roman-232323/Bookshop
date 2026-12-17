# Переплёт · книжный магазин

Роман Кретов · Д1-М4 · Django и SQLite · Новосибирск

## О проекте

- Гость ищет книгу по названию или описанию, выбирает категорию, автора и год издания.
- Гость собирает корзину и может зарегистрироваться, сохранив выбранные книги.
- Покупатель указывает дату рождения для покупок 18+ и оформляет доставку.
- Покупатель видит свои заказы и отменяет новые с возвратом книг на склад.
- Менеджер меняет остатки, проверяет заказы и передаёт их в доставку.
- Менеджер выбирает период отчёта и выгружает выручку, статусы и лидеров продаж в CSV.
- Администратор управляет пользователями, правами и справочниками.

## Данные

- User расширяет AbstractUser полем birth_date. Дата необязательна.
- Category содержит name, slug и description. У Author, Genre и Publisher есть уникальное имя name.
- Book хранит name, slug, description, authors, publisher, genre, category, year, age, price, stock, image, is_active, search_index и даты created_at, updated_at.
- Order хранит user, status, full_name, phone, address, comment, created_at и updated_at.
- OrderItem связывает order и product (книгу), сохраняет price и quantity. Пара «заказ и книга» уникальна. Цена и количество положительны.
- Корзина в сессии сопоставляет идентификаторам книг количество экземпляров.

~~~mermaid
erDiagram
  User ||--o{ Order : places
  Order ||--|{ OrderItem : contains
  Book ||--o{ OrderItem : sold
  Author }|--o{ Book : writes
  Publisher ||--o{ Book : publishes
  Genre ||--o{ Book : describes
  Category ||--o{ Book : groups
~~~
