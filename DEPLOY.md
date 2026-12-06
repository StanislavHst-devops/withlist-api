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
| staging | Після створення сервісу | `ghcr.io/stanislavhst-devops/wishlist-api:sha-68213d6` | Neon `wishlist-staging`; Upstash `wishlist-staging` |
| production | Після створення сервісу | Той самий `sha-68213d6` | Neon `wishlist-prod`; окремий Redis ще не надано |

Обидва Neon проєкти створені на Free у AWS Ohio: [staging](https://console.neon.tech/app/projects/jolly-shadow-23359199), [production](https://console.neon.tech/app/projects/muddy-pine-02385115). [Staging Upstash Redis](https://console.upstash.com/redis/94df5612-cca2-4b00-8dc5-8c60893cc86a/details?teamid=0) також Free у AWS Ohio, TLS увімкнено. Поточний Upstash акаунт дозволяє лише одну безкоштовну базу; другу базу без платіжного методу створити не вдалося. За [умовами Upstash](https://upstash.com/trust/terms) одна людина або організація може мати лише один безкоштовний акаунт. Для prod потрібен окремий ресурс, яким уже законно володіє інший учасник команди й дозволить користуватися, або інший варіант, погоджений з Upstash. Створювати другий акаунт Стаса не можна.

Образ опубліковано після злиття PR #6 і #7: [API CI на `main`](https://github.com/StanislavHst-devops/withlist-api/actions/runs/47669362343) пройшов lint, tests і image push. `sha-68213d6` та `main` мають digest `sha256:c5c0ed0426a188bb39a5135ed5271c29773c7f70d70def13d728792f161b1e67`. На час перевірки новий пакет GHCR приватний: анонімне завантаження повертає HTTP 401. Render ще не розгорнуто; для отримання образу потрібна публічність пакета або registry credential. Адреси API та перевірку `/health` додамо після фактичного розгортання.
