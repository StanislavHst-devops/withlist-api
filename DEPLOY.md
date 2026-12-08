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

8 грудня 2026 року на окремому порожньому локальному PostgreSQL 16 виконано `python -m alembic upgrade head`: пройшли всі три ревізії, `alembic_version=6e829b7c1a40`, у `wishlists` присутні `description` і `details`. Після додавання тесту прав локальний `pytest -q` завершився успішно: **9 тестів**. Це локальний доказ, не доказ міграції production.

### Ролі бази та порядок деплою

У кожному Neon-проєкті `neondb_owner` є власником схеми й виконує Alembic через **прямий** host. Роль `wishlist_app` створено SQL-запитом без членства в `neon_superuser`; вона не може створювати таблиці. API у staging підключено цією роллю через Neon **pooler**. GitHub environments зберігають окремі `DB_MIGRATION_USER`, `DB_MIGRATION_PASSWORD` і `DB_MIGRATION_HOST`; пароль не записано в репозиторій. У цьому PR після Alembic той самий migration job запускає `grant_app_role.py`: він знімає **прямі** старі права ролі API на таблиці й послідовності схеми `public`, потім дає `SELECT`, `INSERT`, `UPDATE`, `DELETE` лише на `users`, `wishlists`, `wish_items`, `wish_item_statuses` і `USAGE` лише на їхні чотири `*_id_seq`. Службова `alembic_version`, сторонні таблиці та послідовності залишаються без прямих прав цієї ролі. Скрипт також прибирає широкі default grants міграційного власника на майбутні об'єкти. Якщо міграція або цей крок не проходять, Render deploy не запускається. На живому Neon цей новий скрипт ще не виконувався: PR не злитий.

На ізольованому PostgreSQL 16 після `upgrade head` і `grant_app_role.py` перевірено: `SELECT`/`INSERT` для `wishlists` — `true`; `SELECT` для `alembic_version` і `CREATE` у схемі — `false`. Окремий login ролі API виконав `SELECT count(*) FROM wishlists`. Після перемикання **чинного staging** на цю роль зовнішні `GET /health` і `GET /wishlists` повернули HTTP 200; `/health` показав `redis=healthy`, `/wishlists` — JSON-масив. Production API ще не розгорнуто.

Новий інтеграційний `tests/test_grant_app_role.py` на **одноразовій локальній** PostgreSQL 16 спочатку навмисно видав `wishlist_app` широкі прямі й default grants на таблиці, послідовності та схему. Після двох послідовних запусків скрипта тест підтвердив DML для чотирьох потрібних таблиць, `USAGE` для чотирьох потрібних ID-послідовностей, відсутність `SELECT` на цих послідовностях і `TRUNCATE` на таблицях, відсутність доступу до `alembic_version`, сторонніх і новостворених таблиць/послідовностей та `CREATE` у схемі. Окремий login ролі API справді прочитав `users` і вставив тестовий рядок через ID-послідовність. Тимчасову БД і роль після тесту видалено. Тест виконується лише з `GRANT_TEST_DISPOSABLE_POSTGRES=true`, локальним host, `DB_NAME=wishlist_test` і `DB_SSLMODE=disable`; ці умови задані тільки для одноразової PostgreSQL у CI. Інакше він пропускається. Успішний CI має показувати саме `passed`, а не `skipped`. Скрипт керує лише прямими правами `wishlist_app` та default grants власника міграцій: права, успадковані від інших ролей або `PUBLIC`, треба звіряти окремо, не змінюючи чужих ролей.

[API CI для коміту `e03f354`](https://github.com/StanislavHst-devops/withlist-api/actions/runs/48143116207) підтвердив `API lint`, `API tests` (**9 passed**, інтеграційний тест окремо має `PASSED`) і збірку `API image`. Staging та production jobs були `skipped`: це перевірка PR, а не запуск на живих базах чи PaaS.

### Ізольовані перевірки до злиття PR

| Перевірка | Фактичний результат |
| --- | --- |
| Порожня база | Три ревізії до `6e829b7c1a40`; обидві колонки `description` і `details` наявні. |
| База зі старою схемою та одним тестовим записом | `upgrade 097b917cc3f3`, вставка запису, `upgrade head`: кількість `wishlists` лишилася 1, старий текст лишився, `details` у старому рядку лишився `NULL`. Роль API після grants не має DDL і доступу до `alembic_version`. |
| Локальний контейнер API, Redis недоступний | `/version` повернув тестовий SHA, `/health` — `status=healthy`, `redis=unhealthy`; `/wishlists` — HTTP 200 та JSON-масив з одним тестовим рядком; `restart_count=0`. |
| Фактичний smoke скрипт | `.github/scripts/smoke.sh` пройшов проти цього контейнера з тестовим SHA. Сценарій не змінював живі сервіси. |
| Локальна репетиція backup/restore | `pg_dump -Fc --no-owner --no-acl` PostgreSQL 16 і `pg_restore` в **окрему** тестову базу: 0,41 с; `users`: 1 рядок, останній id 1; `wishlists`: 1 рядок, останній id 1; `alembic_version=6e829b7c1a40` в обох базах. Це не копія production. |

Для завдання 6 ще потрібні окремі реальні докази: backup/restore **production** Neon після появи даних, коротка недоступність Redis саме на staging із поверненням налаштування, а також проведений production rollback. Локальні перевірки не підміняють ці вимоги.

Прапорці репозиторію `STAGING_ENABLED=false` і `PRODUCTION_ENABLED=false`: jobs деплою поки пропускаються. Production environment має Required reviewers (інший учасник команди) і Prevent self-review. Після злиття PR потрібні окреме ввімкнення, успішний запуск staging і незалежне схвалення production; поточний зелений CI підтверджує lint, тести та збірку PR-образу, а не деплой.

### Аудит конфігурації перед першим автоматичним деплоєм

8 грудня 2026 року через GitHub API звірено **лише назви**, без читання значень секретів і змінних. На рівні репозиторію є `STAGING_ENABLED` і `PRODUCTION_ENABLED`. У `staging` environment є секрети `DB_MIGRATION_HOST`, `DB_MIGRATION_PASSWORD`, `DB_MIGRATION_USER`, `RENDER_DEPLOY_HOOK` і змінні `API_URL`, `DB_NAME`: назви відповідають `ci.yml`. У `production` є три `DB_MIGRATION_*` секрети й `DB_NAME`, але **відсутні** `RENDER_DEPLOY_HOOK` і `API_URL`. Раніше job перевіряв ці два параметри лише після міграції; у цьому PR додано ранню перевірку **до** Alembic для обох середовищ, щоб брак конфігурації зупинив job без зміни схеми. Значення цих параметрів, чинність hook і доступність сервісів цим аудитом не підтверджені. Обидва environments дозволяють deploy лише з `main`; production додатково вимагає незалежного reviewer та забороняє self-review.

В UI-репозиторії відкритий PR #5 має успішні lint/build та image checks. Його workflow публікує SHA-образ у GHCR після push до `main`, але не створює Render сервісів і не деплоїть UI. GitHub environments UI-репозиторію поки немає. У цьому аудиті не вдалося надійно прочитати Render/Aiven console, тому наявність UI-сервісів, production API-сервісу й відсутність клієнтів Aiven **не підтверджені**. Відомий із попередньої перевірки staging API на Render не є доказом готовності цих інших ресурсів.

### Перший staging deploy і baseline для відкату

1. До зміни прапорців підтвердити чинність staging Render hook, доступність staging API та відповідність налаштувань Render: застосунок використовує Neon pooler роллю `wishlist_app`, `DB_SSLMODE=require`, Redis через `rediss://`, окремий `SECRET_KEY`, `ENVIRONMENT` і `ALLOWED_ORIGINS`. Значення не копіювати в Git, PR чи журнали. Зафіксувати попередній Render deploy і образ `sha-68213d6`; його `/version` ще не доводить повний SHA, тому він не є baseline для автоматичного rollback workflow.
2. Після потрібного review PR #10, **перед** його штатним merge у `main`, окремо дозволити `STAGING_ENABLED=true` на рівні репозиторію; `PRODUCTION_ENABLED` залишити вимкненим. `ci.yml` запускає staging лише на `push` до `main`: одна зміна variable без нового push деплой не запускає. Не використовувати прямий push або обхід правил гілки.
3. На merge commit `S` перевірити послідовність jobs: lint → tests → публікація `ghcr.io/stanislavhst-devops/wishlist-api:sha-<перші 7 символів S>` → перевірка наявності staging inputs → Alembic і `grant_app_role.py` на staging → Render hook → smoke. Якщо обов'язкового параметра немає, Alembic не запускається; якщо міграція чи права не застосувалися, Render deploy не виконується. Якщо hook або smoke не пройшли, зупинити подальше просування й розібрати причину; production не вмикати.
4. Після успіху записати **повний** SHA `S`, GHCR digest, URL запуску CI та Render deploy, відповідь `/version` із `sha=S`, `/health` із `status=healthy` і фактичним станом `redis`, відповідь `/wishlists` як JSON-масив. Smoke-скрипт перевіряє загальний `status`, але не вимагає `redis=healthy`, тому поле Redis звірити окремо. Для хмарного UI після появи його URL додати саме цей origin до staging `ALLOWED_ORIGINS` і перевірити браузерний запит із UI.
5. Для **production rollback baseline** спершу завершити окремий production API Render сервіс, `RENDER_DEPLOY_HOOK`, `API_URL`, TLS Redis, UI URL/CORS і безпечну ротацію ще не підключеного Aiven credential. Лише після цього окремо дозволити production job та пройти незалежне схвалення. Перша успішна production викатка образу з повним `APP_SHA` дає baseline `A`. Для демонстрації rollback потрібна **друга**, сумісна й схвалена викатка `B`: тоді ручний `rollback.yml` на `main` приймає повний `previous_sha=A`, перевіряє ancestry, існування образу та його вбудований `APP_SHA`, знову вимагає production approval і виконує smoke без `alembic downgrade`. Старі образи з `APP_SHA=unknown` цей workflow відхиляє. Реального production rollback поки не було.

### Бюджет з'єднань

Зараз команда контейнера запускає один процес `uvicorn` без додаткових workers. SQLAlchemy `create_engine` у встановленій версії має `pool_size=5` і `max_overflow=10`: максимум **15** одночасних клієнтських з'єднань на процес. Для однієї копії Render це `1 × (5 + 10) × 1 = 15`. Прямий запит `SHOW max_connections` у кожному з двох Neon-проєктів повернув **901**; `15 / 901 ≈ 1,7%`. API використовує pooled host, а Alembic — direct host, бо PgBouncer працює в режимі транзакцій і не підходить для деяких міграцій; [документація Neon про pooler](https://neon.com/docs/connect/connection-pooling). При зміні кількості workers або копій цей розрахунок слід повторити.
