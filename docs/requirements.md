# ТЗ — Платформа учёта расходов и бюджетов (Вариант 3)

## 1. Назначение системы
Настольное приложение для персонального учёта доходов, расходов и бюджетов по категориям.
Backend реализован на FastAPI и работает как локальный HTTP-сервер (фоновый daemon-поток),
desktop-интерфейс на CustomTkinter обращается к нему исключительно по HTTP.
Данные хранятся локально в файле SQLite.

## 2. Область применения
Однопользовательское офлайн-приложение без внешней инфраструктуры и без авторизации.
Запускается как обычная Windows-программа (`main.py` / собранный `.exe`).

## 3. Технологический стек
| Слой | Технология |
|------|------------|
| Язык | Python 3.11+ |
| Backend | FastAPI + Uvicorn |
| ORM | SQLAlchemy 2.0 |
| БД | SQLite (локальный файл) |
| Валидация | Pydantic v2 |
| Desktop UI | CustomTkinter (нативное окно, без браузера) |
| Сборка | PyInstaller (`--onefile --windowed`) |

## 4. Архитектура
Строгое слоистое разделение, бизнес-логика отсутствует в роутерах и UI:

- `app/core/` — конфиг (`.env`), подключение к БД, централизованная обработка исключений.
- `app/models/` — SQLAlchemy-модели: `Account`, `Category`, `Transaction`, `Budget`, `RecurringTemplate`.
- `app/schemas/` — Pydantic DTO (Create / Update / Response).
- `app/repositories/` — доступ к данным (SQL-запросы, работа с сессией).
- `app/services/` — бизнес-логика: расчёт балансов, переводы, проверка лимитов 80%/100%.
- `app/routers/` — REST API `/api/v1/...` с корректными HTTP-кодами.
- `ui/` — окна и виджеты CustomTkinter.
- `docs/` — документация, ER-диаграмма, чек-лист ручных проверок.
- `main.py` — точка входа: Uvicorn в потоке → ожидание healthcheck → окно CustomTkinter.

Документация API (Swagger UI) доступна по адресу `http://127.0.0.1:8000/docs`.

## 5. Функциональные требования

### 5.1 Счета (accounts)
- Создание счёта (тип, название, валюта, начальный баланс).
- Просмотр списка и отдельного счёта.
- Редактирование счёта.
- Удаление счёта (запрещено, если по счёту есть транзакции — `409`).
- Баланс счёта пересчитывается при операциях дохода/расхода/перевода.

### 5.2 Категории (categories)
- Создание категории (тип: доход/расход, опционально родительская категория).
- Просмотр списка и отдельной категории.
- Редактирование категории.
- Удаление категории (запрещено при наличии транзакций или бюджета — `409`).
- Уникальность названия в рамках типа категории (`409`).

### 5.3 Транзакции (в развитии)
- Доход / расход по счёту и категории.
- Перевод между счетами (атомарно, в одной транзакции БД).

### 5.4 Бюджеты (в развитии)
- Наличие лимит-записей.

## 6. Ключевые бизнес-правила
1. Нельзя создать расход или перевод, если на счёте недостаточно средств — `409 Conflict`.
2. При добавлении расхода проверяется месячный лимит по категории:
   - `>= 80%` лимита → предупреждение `warning: "Достигнуто 80% лимита"`.
   - `> 100%` лимита → статус `exceeded`; при флаге `is_strict=True` операция блокируется с кодом `409`.
3. Перевод между счетами выполняется атомарно в одной транзакции БД.

## 7. Модель данных (ER)
```
Account 1 ──── * Transaction * ──── 1 Category
Account 1 ──── * Transaction (target_account_id, для переводов)
Category 1 ──── * Transaction
Category 1 ──── * Budget
Category 1 ──── * Category (самореферентная связь parent/children)
Account 1 ──── * RecurringTemplate
Category 1 ──── * RecurringTemplate
```

Сущности:
- **Account**: `id`, `name`, `type` (cash/bank/card/savings), `balance`, `currency`, `is_active`, `created_at`, `updated_at`.
- **Category**: `id`, `name`, `type` (income/expense), `parent_id`, `is_active`, `created_at`, `updated_at`.
- **Transaction**: `id`, `account_id`, `target_account_id`, `category_id`, `type` (income/expense/transfer), `amount`, `description`, `occurred_at`, `created_at`.
- **Budget**: `id`, `category_id`, `year`, `month`, `limit_amount`, `is_strict`, `created_at`, `updated_at`. Уникально `(category_id, year, month)`.
- **RecurringTemplate**: `id`, `name`, `account_id`, `target_account_id`, `category_id`, `type`, `amount`, `description`, `interval` (daily/weekly/monthly), `next_run_date`, `is_active`, `created_at`, `updated_at`.

## 8. API (REST, `/api/v1`)
Все ответы — JSON. Ошибки возвращаются в едином формате без стектрейсов:
```json
{ "error": { "code": "not_found", "message": "Счёт не найден", "details": null } }
```

| Метод | Путь | Описание | Коды |
|-------|------|----------|------|
| GET | `/health` | Проверка доступности backend | 200 |
| GET | `/api/v1/accounts` | Список счетов | 200 |
| POST | `/api/v1/accounts` | Создать счёт | 201, 409, 422 |
| GET | `/api/v1/accounts/{id}` | Счёт по id | 200, 404 |
| PATCH | `/api/v1/accounts/{id}` | Обновить счёт | 200, 404, 422 |
| DELETE | `/api/v1/accounts/{id}` | Удалить счёт | 204, 404, 409 |
| GET | `/api/v1/categories` | Список категорий | 200 |
| POST | `/api/v1/categories` | Создать категорию | 201, 400, 404, 409, 422 |
| GET | `/api/v1/categories/{id}` | Категория по id | 200, 404 |
| PATCH | `/api/v1/categories/{id}` | Обновить категорию | 200, 404, 409, 422 |
| DELETE | `/api/v1/categories/{id}` | Удалить категорию | 204, 404, 409 |

## 9. Нефункциональные требования
- Backend слушает только `127.0.0.1` (без выхода в сеть).
- Ответы об ошибках строго в JSON, без трассировки стека.
- Конфигурация через `.env` (пример — `.env.example`).
- Запуск одной командой / одним `.exe`, без ручного поднятия сервера.
- Время старта backend до healthcheck — не более нескольких секунд.
