# Платформа учёта расходов и бюджетов (Вариант 3)

Настольное приложение для персонального учёта доходов, расходов и месячных
бюджетов по категориям. Backend работает как локальный HTTP-сервер (фоновый
daemon-поток Uvicorn на `127.0.0.1:8000`), desktop-интерфейс на CustomTkinter
обращается к нему **только по HTTP**. Все данные хранятся локально в файле
SQLite рядом с программой — без внешней инфраструктуры и без авторизации.

## Возможности

- **Счета** — наличные, карты, банковские и накопительные счета с автоматическим
  пересчётом баланса при операциях.
- **Категории** — доходные и расходные, с поддержкой подкатегорий.
- **Операции** — доходы и расходы, с фильтрацией по счёту, категории, типу и датам.
- **Переводы между счетами** — атомарно в одной транзакции БД.
- **Бюджеты (лимиты)** — месячные лимиты по категориям расходов со статусами
  `ok` / `warning` (>= 80%) / `exceeded` (> 100%) и строгим режимом `is_strict`
  (блокировка превышения с кодом `409`).
- **Аналитика** — сводка доходов/расходов, чистый итог и разбивка расходов по
  категориям с долями в процентах.
- **Регулярные шаблоны** — CRUD + применение шаблона, создающее реальную операцию
  с обычной проверкой баланса и лимитов.
- **Экспорт в CSV** — выгрузка операций с теми же фильтрами, что у списка,
  в UTF-8 с BOM (корректное открытие кириллицы в Excel на Windows).

## Стек технологий

| Слой | Технология |
|------|------------|
| Язык | Python 3.11+ (проверено на 3.14) |
| Backend | FastAPI + Uvicorn |
| ORM | SQLAlchemy 2.0 |
| БД | SQLite (локальный файл) |
| Валидация | Pydantic v2 + pydantic-settings |
| Desktop UI | CustomTkinter + httpx |
| Сборка | PyInstaller (`--onefile --windowed`) |

## Архитектура и структура слоёв

Строгое слоистое разделение: `routers → services → repositories → models`.
Бизнес-логика отсутствует в роутерах и UI.

```
UUUC/
├── app/
│   ├── core/            # конфиг (.env), подключение к БД, обработчики исключений (JSON без стектрейсов)
│   ├── models/          # SQLAlchemy-модели: Account, Category, Transaction, Budget, RecurringTemplate
│   ├── schemas/         # Pydantic DTO (Create / Update / Response)
│   ├── repositories/    # доступ к данным: SQL-запросы и работа с сессией БД
│   ├── services/        # бизнес-логика: балансы, переводы, лимиты 80%/100%, аналитика
│   ├── routers/         # REST API эндпоинты /api/v1/... с корректными HTTP-кодами
│   └── main.py          # фабрика FastAPI-приложения (роутеры, Swagger, обработчики ошибок)
├── ui/                  # окна и виджеты CustomTkinter (api_client.py, app.py)
├── docs/                # документация: ER-диаграмма, ТЗ, чек-лист ручных проверок
├── main.py              # точка входа: Uvicorn в потоке → healthcheck → окно CustomTkinter
├── requirements.txt     # зависимости
└── .env.example         # пример конфигурации
```

**Поток запроса:** UI/клиент → `app/routers` (валидация + HTTP-коды) →
`app/services` (бизнес-правила) → `app/repositories` (запросы к БД) →
`app/models` (таблицы).

## Запуск

### 1. Установка зависимостей

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Конфигурация (необязательно)

```powershell
Copy-Item .env.example .env
```

По умолчанию используются: БД `sqlite:///./expense_platform.db`,
хост `127.0.0.1`, порт `8000`.

### 3. Запуск из исходников

Обычный запуск (backend + desktop UI):

```powershell
python main.py
```

Порядок: Uvicorn поднимается в фоновом daemon-потоке → ожидается `GET /health`
→ открывается окно CustomTkinter.

### 4. Режим `--api-only` (только backend, без окна)

```powershell
python main.py --api-only
```

Удобно для отладки через Swagger UI. Остановка — `Ctrl+C`.

### 5. Swagger UI

После старта backend документация API доступна по адресу:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- OpenAPI-схема: <http://127.0.0.1:8000/openapi.json>

### 6. Сборка `.exe` (опционально)

```powershell
pyinstaller --onefile --windowed --name ExpensePlatform main.py
```

## Примеры HTTP-запросов

Все ответы — JSON. Базовый префикс API — `/api/v1`. Ошибки возвращаются в
едином формате без стектрейсов:

```json
{ "error": { "code": "not_found", "message": "Счёт не найден" } }
```

### Пример 1. Создание счёта — `POST /api/v1/accounts`

Запрос:

```http
POST http://127.0.0.1:8000/api/v1/accounts
Content-Type: application/json

{
  "name": "Карта Сбербанк",
  "type": "card",
  "currency": "RUB",
  "initial_balance": 50000
}
```

Ответ — `201 Created`:

```json
{
  "name": "Карта Сбербанк",
  "type": "card",
  "currency": "RUB",
  "is_active": true,
  "id": 1,
  "balance": 50000.0,
  "created_at": "2026-12-22T10:00:00",
  "updated_at": "2026-12-22T10:00:00"
}
```

### Пример 2. Расход с предупреждением о лимите — `POST /api/v1/transactions`

Предусловие: у категории расходов `Продукты` (`category_id = 2`) на текущий
месяц задан бюджет с лимитом `10000` (`POST /api/v1/budgets`), уже потрачено
`5000`. Новый расход `3500` доводит траты до `8500` — это `85%` лимита, поэтому
в ответе возвращается `status: "warning"` и текст предупреждения.

Запрос:

```http
POST http://127.0.0.1:8000/api/v1/transactions
Content-Type: application/json

{
  "account_id": 1,
  "category_id": 2,
  "type": "expense",
  "amount": 3500,
  "description": "Супермаркет"
}
```

Ответ — `201 Created` (фрагмент `budget` добавлен сервисом бюджетов):

```json
{
  "id": 3,
  "account_id": 1,
  "target_account_id": null,
  "category_id": 2,
  "type": "expense",
  "amount": 3500.0,
  "description": "Супермаркет",
  "occurred_at": "2026-12-22T18:30:00",
  "created_at": "2026-12-22T18:30:01",
  "updated_at": "2026-12-22T18:30:01",
  "budget": {
    "budget_id": 1,
    "limit_amount": 10000.0,
    "spent": 8500.0,
    "usage_percent": 85.0,
    "status": "warning",
    "warning": "Достигнуто 80% лимита"
  }
}
```

> Если у бюджета `is_strict = true`, а расход выводит траты выше `100%`, операция
> блокируется с `409 Conflict` (код `budget_limit_exceeded`), и баланс счёта не
> изменяется.

### Пример 3. Сводка за месяц — `GET /api/v1/analytics/summary`

Запрос:

```http
GET http://127.0.0.1:8000/api/v1/analytics/summary?month=2026-12
```

Период можно задать либо одним параметром `month=YYYY-MM`, либо парой
`date_from` / `date_to` (оба — включительно).

Ответ — `200 OK`:

```json
{
  "date_from": "2026-12-01",
  "date_to": "2026-12-31",
  "total_income": 60000.0,
  "total_expense": 8500.0,
  "net": 51500.0,
  "expense_by_category": [
    {
      "category_id": 2,
      "category_name": "Продукты",
      "amount": 8500.0,
      "share_percent": 100.0
    }
  ]
}
```

## Документация

- [ТЗ проекта](docs/requirements.md)
- [ER-диаграмма базы данных](docs/er-diagram.md)
- [Результаты ручных проверок](docs/check-results.md)
- [Состояние проекта / ТЗ по этапам](PROJECT_STATE.md)

## Ключевые бизнес-правила

1. Нельзя создать расход или перевод, если на счёте недостаточно средств —
   `409 Conflict` (код `insufficient_funds`), баланс не изменяется.
2. При добавлении расхода проверяется месячный лимит по категории:
   - `>= 80%` — предупреждение `warning: "Достигнуто 80% лимита"`;
   - `> 100%` — статус `exceeded`; при `is_strict = true` операция блокируется
     с `409 Conflict`.
3. Перевод между счетами выполняется атомарно в одной транзакции БД.
