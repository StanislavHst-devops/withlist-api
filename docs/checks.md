# Перевірки конвеєра API

## Блокування злиття (завдання 4)

1. Pull request зі свідомо зламаним кодом: червона перевірка, кнопка злиття заблокована.

   ![Злиття заблоковане](assets/01-blocked.jpg)

2. Журнал прогону з рядком помилки.

   ![Журнал помилки](assets/02-log.jpg)

3. Той самий pull request після виправлення: зелено, кнопка активна.

   ![Злиття дозволене](assets/03-green.jpg)

## Ефект кешу (завдання 5)

| Прогін | Час |
|---|---|
| Без кешу | 1 хв 9 с (`API lint` 23 с + `API tests` 46 с) |
| З кешем | 49 с (`API lint` 11 с + `API tests` 38 с) |

### Без кешу

![API Lint без кешу](assets/without-cache-api-lint.jpg)
![API Tests без кешу](assets/without-cache-api-tests.jpg)

### З кешем

![API Lint з кешем](assets/with-cache-api-lint.jpg)
![API Tests з кешем](assets/with-cache-api-tests.jpg)

Час узято зі сторінок job'ів у GitHub Actions. Це сума двох job'ів, бо `API tests` стартує після `API lint`. Кеш скоротив прогін приблизно на 20 с (≈29 %).

Деталі по кроках:

| Крок | Без кешу | З кешем |
|---|---|---|
| `API lint`: Set up Python | 5 с | 2 с |
| `API lint`: pip install | 8 с | 6 с |
| `API tests`: Set up Python | 7 с | 5 с |
| `API tests`: pip install | 7 с | 6 с |
| `API tests`: pytest | 2 с | 2 с |

Найдовший крок: **Initialize containers** у job'і `API tests` (15 с без кешу, 14 с з кешем): завантаження образів Postgres і Redis та очікування їхньої готовності.
