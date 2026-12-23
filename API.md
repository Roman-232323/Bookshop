# REST API «Переплёта»

Django отвечает за данные, доступ и правила заказов. [Bookshop-react](https://github.com/Roman-232323/Bookshop-react) запускается отдельно. Обе витрины работают с одной базой. Корзины разделены между браузерным хранилищем React и сессией старого сайта.

## Запуск

Выполните шаги из [README](README.md#локальный-запуск) для Django. Во втором терминале клонируйте Bookshop-react, перейдите в него и выполните `npm ci`, затем `npm run dev`. Откройте http://localhost:5173. Vite перенаправляет /api и /media в http://127.0.0.1:8000. При прямых запросах разрешены источники localhost и 127.0.0.1 на порту 5173.

Для проверки используйте buyer / Reader-2026! и manager / Manager-2026! только в локальной базе. Команда `python manage.py seed_demo` сохраняет существующие пароли и остатки. JWT подписываются локальным ключом из .jwt-key, который исключён из Git. Для постоянного окружения задайте приватную переменную JWT_SIGNING_KEY. Проект настроен для разработки.

## Запросы

Общий префикс маршрутов — `/api`. После входа передавайте `Authorization: Bearer <access>`. Срок действия access составляет 15 минут, refresh — 7 дней. JSON содержит числа для денежных значений. Даты передаются в формате ГГГГ-ММ-ДД.

| Метод и путь | Доступ | Данные или результат |
|---|---|---|
| POST /auth/register/ | Все | Логин, пароль от 8 символов и необязательная birth_date |
| POST /auth/token/ | Все | username, password → access, refresh |
| POST /auth/token/refresh/ | Все | refresh → access |
| GET, PATCH /auth/me/ | Пользователь | Профиль, is_manager, is_adult. Изменять можно только birth_date |
| GET /catalog/products/ | Все | count, next, previous, results по 12 книг |
| GET /catalog/products/{id}/ | Все | Активная книга с авторами, издательством, остатком и обложкой |
| GET /catalog/references/ | Все | categories, genres, authors, publishers, years |
| GET /catalog/genres/ и /catalog/authors/ | Все | Список id и name |
| GET, POST /orders/ | Пользователь | Свои заказы или оформление заказа |
| GET /orders/{id}/ | Владелец | Заказ с позициями и итогом |
| POST /orders/{id}/cancel/ | Владелец | Отмена нового заказа с возвратом остатка |
| GET, POST /manager/books/ | Менеджер | Все книги или создание издания |
| GET, PATCH, PUT, DELETE /manager/books/{id}/ | Менеджер | Просмотр, изменение, удаление. Для книги в заказах можно снять флаг is_active |
| GET /manager/orders/ | Менеджер | Все заказы с фильтром ?status=new |
| GET, PATCH /manager/orders/{id}/ | Менеджер | Просмотр или изменение статуса |
| GET /manager/reports/ | Менеджер | Выручка по дням, статусы, топ-10, итог |
| GET /manager/reports/csv/ | Менеджер | CSV в UTF-8 с разделителем «точка с запятой» |

Кабинет менеджера доступен группе «Менеджеры» и суперпользователю. Признака is_staff недостаточно. Без входа защищённый маршрут вернёт 401, покупателю в кабинете — 403, для чужого заказа на витрине — 404. Ошибки проверки данных возвращают 400.

### Примеры JSON

Вход через POST /api/auth/token/

~~~json
{"username":"buyer","password":"Reader-2026!"}
~~~

Регистрация через POST /api/auth/register/

~~~json
{"username":"reader42","password":"MyReading-2026!","birth_date":"2000-05-08"}
~~~

В каталоге используйте search, category, genre, author, year, page и ordering. Пример запроса — `GET /api/catalog/products/?search=МАСТЕР&year=2024&ordering=-price&page=1`. Для связей передавайте id из справочников. Сортировка работает по price, year, name, created_at и id. Минус меняет порядок.

Заказ через POST /api/orders/

~~~json
{
  "full_name":"Иван Петров",
  "phone":"+7 000 000-00-00",
  "address":"Тестовая ул., 1",
  "items":[{"product_id":1,"quantity":2}]
}
~~~

Сервис place_order берёт цену из базы и проверяет возраст и остатки в одной транзакции. При ошибке любой позиции изменения откатываются. Покупатель может отменить только новый заказ. Для менеджера доступны new → confirmed → shipped → done и отмена из new или confirmed.

Изменение статуса через PATCH /api/manager/orders/1/

~~~json
{"status":"confirmed"}
~~~

Добавление книги через POST /api/manager/books/

~~~json
{"name":"Новая книга","authors":[1],"publisher":1,"genre":1,"category":1,"age":12,"year":2025,"price":540,"stock":4}
~~~

Для изображения передайте те же поля через multipart/form-data с файлом image. Повторите поле authors для каждого автора.

Отчёты принимают date_from и date_to включительно. По умолчанию выбран период из 30 календарных дней по времени Новосибирска. В отчёте учитываются статусы всех заказов. Отменённые исключены из выручки и топ-10. Для заказов без продаж список daily пуст.

~~~json
{"date_from":"2026-11-24","date_to":"2026-12-23","daily":[{"day":"2026-12-23","revenue":740}],"statuses":[["Новый",1]],"top":[{"product_id":1,"product__name":"Мастер и Маргарита","revenue":740}],"total":740}
~~~

## Проверки

В окружении проекта выполните `python manage.py check`, `python manage.py makemigrations --check` и `python manage.py test`. Для запуска только тестов REST используйте `python manage.py test api`.
