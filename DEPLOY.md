# Lab 6: API у staging і production

## Міграції

Перевірка виконана 6 грудня 2026 року на одноразовому порожньому PostgreSQL 16. До виправлення `alembic upgrade head` вивів:

```text
Running upgrade  -> b53f680d0719, create initial tables
Running upgrade b53f680d0719 -> 097b917cc3f3, Make full_name nullable
psycopg2.errors.UndefinedTable: relation "users" does not exist
[SQL: ALTER TABLE users ALTER COLUMN full_name DROP NOT NULL]
```

Таблиць у `public` після помилки не було: DDL відкотився транзакцією. Причина: перша ревізія містила `pass`, хоча друга змінювала таблицю `users`.

Перша ревізія тепер створює `users`, `wishlists`, `wish_items`, `wish_item_statuses`, зовнішні ключі й індекси. Друга ревізія, як і раніше, робить `users.full_name` необов'язковим. На **новій** порожній локальній базі:

```text
$ python -m alembic upgrade head
Running upgrade  -> b53f680d0719, create initial tables
Running upgrade b53f680d0719 -> 097b917cc3f3, Make full_name nullable

$ psql -Atc "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
alembic_version
users
wish_item_statuses
wish_items
wishlists

$ psql -Atc "SELECT version_num FROM alembic_version"
097b917cc3f3

$ python -m alembic check
No new upgrade operations detected.
```

На окремому порожньому Neon `wishlist-staging` виконано SQL, згенерований `alembic upgrade head --sql`: усі 17 операторів завершилися успішно однією транзакцією. Перевірка в Neon SQL Editor повернула ті самі п'ять таблиць і `alembic_version=097b917cc3f3`. Базу production не змінювали.

Alembic бере `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` і `DB_SSLMODE` з того самого модуля, що й API. Значення `sqlalchemy.url` в `alembic.ini` більше немає. Для хмарного PostgreSQL потрібен `DB_SSLMODE=require`; для локального контейнера — `disable`.

### База Lab 5, у якій таблиці вже є

Спочатку зробити резервну копію та звірити структуру `users`, `wishlists`, `wish_items`, `wish_item_statuses`: колонки, типи, nullable, зовнішні ключі та індекси. Перевірити `alembic current`. Якщо ревізія вже `097b917cc3f3` і `alembic check` не знаходить різниці, нічого змінювати не треба. Якщо таблиці повністю відповідають кінцевій схемі, але версія Alembic відсутня, виконати `alembic stamp head`, а потім `alembic check`. `stamp` лише записує версію, не створює й не видаляє таблиці. При розбіжностях спершу скласти окрему міграцію за фактичною схемою; не запускати першу ревізію поверх наявних таблиць і не ставити `stamp` навмання. Дані Lab 5 під час цієї перевірки не змінювалися.

## API і конфігурація

Один образ API має працювати у двох окремих сервісах. Для кожного потрібні власні Neon PostgreSQL, Upstash Redis, `SECRET_KEY`, `ALLOWED_ORIGINS` і `ENVIRONMENT`. Значення секретів задають лише у налаштуваннях PaaS та GitHub environments, без комітів і виводу в CI. PostgreSQL використовує `sslmode=require`, Redis — `rediss://` із перевіркою TLS. `ALLOWED_ORIGINS` має містити адресу UI саме цього середовища після її визначення в завданні 4.

Контейнер слухає `0.0.0.0:$PORT` (`8000`, якщо `PORT` не заданий). Локально образ зібрано через `docker build`; з `PORT=18080` та навмисно недоступним тестовим Redis `/health` повернув HTTP 200: `{"status":"healthy","redis":"unhealthy"}`. Це перевірка локального контейнера, не підтвердження роботи PaaS.

| Середовище | URL API | Образ GHCR за SHA | База й Redis |
| --- | --- | --- | --- |
| staging | https://wishlist-api-staging-3dvb.onrender.com | `ghcr.io/stanislavhst-devops/wishlist-api:sha-68213d6` | Neon `wishlist-staging`; Upstash `wishlist-staging` |
| production | Після створення сервісу | Ще не визначено | Neon `wishlist-prod`; Aiven Valkey Free створено, ще не підключено |

Обидва Neon проєкти створені на Free у AWS Ohio: [staging](https://console.neon.tech/app/projects/jolly-shadow-23359199), [production](https://console.neon.tech/app/projects/muddy-pine-02385115). [Staging Upstash Redis](https://console.upstash.com/redis/94df5612-cca2-4b00-8dc5-8c60893cc86a/details?teamid=0) також Free у AWS Ohio, TLS увімкнено. Поточний Upstash акаунт дозволяє лише одну безкоштовну базу; другу базу без платіжного методу створити не вдалося. За [умовами Upstash](https://upstash.com/trust/terms) одна людина або організація може мати лише один безкоштовний акаунт. Для production створено окремий [Aiven Valkey Free](https://console.aiven.io/account/a5fcad5181c7/project/rotarstanislav4-9240/services/wishlist-prod-valkey/overview) з `rediss://`, але його ще не підключено до API. Це заміна Upstash, тому буквальна вимога лабораторної щодо двох Upstash баз поки не виконана.

Образ опубліковано після злиття PR #6 і #7: [API CI на `main`](https://github.com/StanislavHst-devops/withlist-api/actions/runs/47669362343) пройшов lint, tests і image push. `sha-68213d6` та `main` мають digest `sha256:c5c0ed0426a188bb39a5135ed5271c29773c7f70d70def13d728792f161b1e67`. Пакет `wishlist-api` став публічним; анонімний `docker pull` з порожнім Docker config завантажив `sha-68213d6` з тим самим digest. У завантаженому образі 22 файли `/app`, шляхів `.env`, `.git`, ключів чи секретів немає; в історії образу маркерів секретів теж немає. Інші пакети не змінювалися.

Staging працює як [безкоштовний Web Service на Render](https://dashboard.render.com/web/srv-dcaom768bjmc73asromg), регіон Ohio. [Перший deploy](https://dashboard.render.com/web/srv-dcaom768bjmc73asromg/deploys/dep-dcaom7m8bjmc73asrq2g) завершився успішно 6 грудня 2026 року. Сервіс взяв саме тег `sha-68213d6` із GHCR, встановлено health check path `/health`, `PORT=10000`. Зовнішні перевірки: `GET /health` → HTTP 200, `{"status":"healthy","redis":"healthy"}`; `GET /wishlists` → HTTP 200, `[]` (читання таблиці PostgreSQL). Під час першого деплою `ALLOWED_ORIGINS=http://localhost:5174`, бо адреса хмарного staging UI із завдання 4 ще не визначена; після його розгортання цю змінну слід замінити на фактичну адресу UI. Секрети staging зберігаються тільки у змінних Render; їхні значення у файлі відсутні. Production API наразі не розгортали.

## Підготовлений конвеєр і сумісна зміна схеми

У відкритому PR конвеєр спочатку публікує образ з тегом SHA, застосовує міграцію staging і виконує smoke test через `/version`, `/health` та `/wishlists`. Production використовує той самий тег після незалежного схвалення в GitHub environment. Ручний rollback не запускає downgrade бази й перед деплоєм перевіряє, що попередній образ справді містить запитаний SHA. Опублікований раніше `sha-acfc4ee` має `/version`, але повертає `unknown`, тому не придатний для такого відкату. Перший перевірений rollback потребує двох нових образів, зібраних із переданим `GIT_SHA`.

Третя ревізія Alembic `6e829b7c1a40` лише додає nullable-колонку `wishlists.details`. Поточна версія API читає стару `description`, якщо `details` порожня, і записує нове значення в обидві колонки. Стара версія API продовжує працювати зі старою колонкою. Видалення `description` не входить у цей крок: перед contract потрібні окрема перевірена викатка, звірка даних, резервна копія та підтверджена сумісність. Безперервність production поки не перевірена.

8 грудня 2026 року на окремому порожньому локальному PostgreSQL 16 виконано `python -m alembic upgrade head`: пройшли всі три ревізії, `alembic_version=6e829b7c1a40`, у `wishlists` присутні `description` і `details`. Локальні `ruff check .` і `pytest -q` завершилися успішно: **8 тестів**. Це локальний доказ, не доказ міграції production.
