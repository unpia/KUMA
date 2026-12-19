# ER-диаграмма базы данных

Схема текущей базы данных SQLite (SQLAlchemy-модели из `app/models/`).
Сущности соответствуют таблицам: `accounts`, `categories`, `transactions`, `budgets`, `recurring_templates`.

```mermaid
erDiagram
    ACCOUNT {
        int id PK
        string name "VARCHAR(100), NOT NULL"
        enum type "account_type: cash|bank|card|savings"
        decimal balance "NUMERIC(14,2), default 0.00"
        string currency "VARCHAR(3), default RUB"
        bool is_active "default true"
        datetime created_at
        datetime updated_at
    }

    CATEGORY {
        int id PK
        string name "VARCHAR(100), NOT NULL"
        enum type "category_type: income|expense"
        int parent_id FK "-> categories.id, NULL"
        bool is_active "default true"
        datetime created_at
        datetime updated_at
    }

    TRANSACTION {
        int id PK
        int account_id FK "-> accounts.id, NOT NULL"
        int target_account_id FK "-> accounts.id, NULL"
        int category_id FK "-> categories.id, NULL"
        enum type "transaction_type: income|expense|transfer"
        decimal amount "NUMERIC(14,2), NOT NULL"
        string description "VARCHAR(255), NULL"
        datetime occurred_at "NOT NULL"
        datetime created_at
        datetime updated_at
    }

    BUDGET {
        int id PK
        int category_id FK "-> categories.id, NOT NULL"
        int year "NOT NULL"
        int month "NOT NULL"
        decimal limit_amount "NUMERIC(14,2), NOT NULL"
        bool is_strict "default false"
        datetime created_at
        datetime updated_at
    }

    RECURRING_TEMPLATE {
        int id PK
        string name "VARCHAR(100), NOT NULL"
        int account_id FK "-> accounts.id, NOT NULL"
        int target_account_id FK "-> accounts.id, NULL"
        int category_id FK "-> categories.id, NULL"
        enum type "transaction_type: income|expense|transfer"
        decimal amount "NUMERIC(14,2), NOT NULL"
        string description "VARCHAR(255), NULL"
        enum interval "recurring_interval: daily|weekly|monthly"
        date next_run_date "NOT NULL"
        bool is_active "default true"
        datetime created_at
        datetime updated_at
    }

    ACCOUNT ||--o{ TRANSACTION : "операции счёта (account_id)"
    ACCOUNT o|--o{ TRANSACTION : "входящие переводы (target_account_id)"
    ACCOUNT ||--o{ RECURRING_TEMPLATE : "шаблоны счёта (account_id)"
    ACCOUNT o|--o{ RECURRING_TEMPLATE : "шаблоны-получатели (target_account_id)"
    CATEGORY ||--o{ TRANSACTION : "операции категории (category_id)"
    CATEGORY ||--o{ BUDGET : "бюджеты категории (category_id)"
    CATEGORY ||--o{ RECURRING_TEMPLATE : "шаблоны категории (category_id)"
    CATEGORY ||--o{ CATEGORY : "родитель -> подкатегории (parent_id)"
```

## Пояснения

- **Первичные ключи**: у всех таблиц суррогатный `id` (INTEGER, автоинкремент).
- **Внешние ключи и правила удаления**:
  - `transactions.account_id` → `accounts.id`, `ON DELETE RESTRICT`;
  - `transactions.target_account_id` → `accounts.id`, `ON DELETE RESTRICT` (NULL для не-переводов);
  - `transactions.category_id` → `categories.id`, `ON DELETE SET NULL`;
  - `budgets.category_id` → `categories.id`, `ON DELETE CASCADE`;
  - `recurring_templates.account_id` → `accounts.id`, `ON DELETE CASCADE`;
  - `recurring_templates.target_account_id` → `accounts.id`, `ON DELETE SET NULL`;
  - `recurring_templates.category_id` → `categories.id`, `ON DELETE SET NULL`;
  - `categories.parent_id` → `categories.id`, `ON DELETE SET NULL` (самоссылка для подкатегорий).
- **Уникальность**: `budgets` имеет составной ключ `UNIQUE (category_id, year, month)` (`uq_budget_category_period`) — один бюджет на категорию в месяц.
- **Индексы**: внешние ключи `transactions.account_id`, `transactions.target_account_id`, `transactions.category_id`, `budgets.category_id`, `recurring_templates.account_id`, `recurring_templates.category_id`, `categories.parent_id`.
- **Типы enum** (хранятся строкой через `SAEnum`):
  - `account_type`: `cash`, `bank`, `card`, `savings`;
  - `category_type`: `income`, `expense`;
  - `transaction_type`: `income`, `expense`, `transfer`;
  - `recurring_interval`: `daily`, `weekly`, `monthly`.
- **Метки времени**: `created_at` / `updated_at` добавляются через `TimestampMixin` (`DateTime`, `server_default=now()`, `onupdate=now()`).
- **Кардинальность**:
  - `||--o{` — «ровно один к нулю-или-многим» (необязательный внешний ключ отсутствует);
  - `o|--o{` — «ноль-или-один к нулю-или-многим» (необязательная связь, например счёт-получатель).
