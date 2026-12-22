"""Десктоп-интерфейс (CustomTkinter): 4 вкладки приложения.

Вкладки: «Операции», «Счета», «Бюджеты», «Аналитика». UI общается с локальным
backend строго через HTTP (ui.api_client.ApiClient) и покрывает все эндпоинты
`/api/v1`. Любая ошибка сервера (400/404/409/422) или недоступный backend
показываются понятным сообщением (JSON `error.message`) без падения окна.
"""

from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox
from typing import Any, Callable

import customtkinter as ctk

from app.core.config import settings
from ui.api_client import ApiClient, ApiError

ACCOUNT_TYPE_LABELS = {
    "cash": "Наличные",
    "card": "Карта",
    "savings": "Накопительный",
    "bank": "Банк",
}
CATEGORY_TYPE_LABELS = {"expense": "Расход", "income": "Доход"}
TX_TYPE_LABELS = {"expense": "Расход", "income": "Доход", "transfer": "Перевод"}
TX_LABEL_TO_TYPE = {label: value for value, label in TX_TYPE_LABELS.items()}
INTERVAL_LABELS = {
    "daily": "Ежедневно",
    "weekly": "Еженедельно",
    "monthly": "Ежемесячно",
}
INTERVAL_LABEL_TO_VALUE = {label: value for value, label in INTERVAL_LABELS.items()}
STATUS_LABELS = {"ok": "В норме", "warning": "80% лимита", "exceeded": "Превышение"}
PROGRESS_COLORS = {"ok": "#2ecc71", "warning": "#f1c40f", "exceeded": "#e74c3c"}
ROW_PADX = 8
ROW_PADY = 2


def _fmt_money(value: Any) -> str:
    """Отформатировать денежное значение из JSON (число или строка)."""
    try:
        return f"{float(value):,.2f} ₽".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


def _fmt_percent(value: Any) -> str:
    try:
        return f"{float(value):.2f} %"
    except (TypeError, ValueError):
        return str(value)


class MainWindow(ctk.CTk):
    """Главное окно приложения с четырьмя вкладками."""

    def __init__(self, client: ApiClient | None = None) -> None:
        super().__init__()
        self.client = client or ApiClient()
        self._owns_client = client is None

        # Кэш данных, загруженных с backend.
        self._accounts: list[dict[str, Any]] = []
        self._categories: list[dict[str, Any]] = []
        self._transactions: list[dict[str, Any]] = []
        self._templates: list[dict[str, Any]] = []
        self._budgets: list[dict[str, Any]] = []

        # Соответствия «подпись в списке» -> id.
        self._account_options: dict[str, int] = {}
        self._all_category_options: dict[str, int] = {}
        self._expense_category_options: dict[str, int] = {}
        self._income_category_options: dict[str, int] = {}

        # Режим редактирования бюджета (None — создание нового).
        self._editing_budget_id: int | None = None

        self.title("Платформа учёта расходов и бюджетов")
        self.geometry("1180x760")
        self.minsize(1000, 620)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_header()
        self._build_tabs()
        self._build_statusbar()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self.refresh_all)

    # --- Компоновка -------------------------------------------------------------

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header, text="Платформа учёта расходов", font=ctk.CTkFont(size=18, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(
            header,
            text=f"Локальный API: {settings.base_url}",
            font=ctk.CTkFont(size=12),
            text_color=("gray30", "gray70"),
        ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

    def _build_tabs(self) -> None:
        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=12, pady=12)
        for name in ("Операции", "Счета", "Бюджеты", "Аналитика"):
            self.tabs.add(name)

        self._build_operations_tab(self.tabs.tab("Операции"))
        self._build_accounts_tab(self.tabs.tab("Счета"))
        self._build_budgets_tab(self.tabs.tab("Бюджеты"))
        self._build_analytics_tab(self.tabs.tab("Аналитика"))

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="Готово")
        ctk.CTkLabel(
            self, textvariable=self.status_var, anchor="w", font=ctk.CTkFont(size=12)
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))

    # ==========================================================================
    # Вкладка «Операции»
    # ==========================================================================

    def _build_operations_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(2, weight=1)

        # --- Форма создания операции ---
        form = ctk.CTkFrame(master)
        form.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))

        ctk.CTkLabel(form, text="Тип").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.tx_type_menu = ctk.CTkOptionMenu(
            form,
            values=list(TX_TYPE_LABELS.values()),
            width=120,
            command=lambda _=None: self._on_tx_type_changed(),
        )
        self.tx_type_menu.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(form, text="Счёт").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.tx_account_menu = ctk.CTkOptionMenu(form, values=["—"], width=180)
        self.tx_account_menu.grid(row=0, column=3, padx=4, pady=10)

        self.tx_target_label = ctk.CTkLabel(form, text="Получатель")
        self.tx_target_label.grid(row=0, column=4, padx=(10, 4), pady=10)
        self.tx_target_menu = ctk.CTkOptionMenu(form, values=["—"], width=180)
        self.tx_target_menu.grid(row=0, column=5, padx=4, pady=10)

        self.tx_category_label = ctk.CTkLabel(form, text="Категория")
        self.tx_category_label.grid(row=0, column=6, padx=(10, 4), pady=10)
        self.tx_category_menu = ctk.CTkOptionMenu(form, values=["—"], width=180)
        self.tx_category_menu.grid(row=0, column=7, padx=4, pady=10)

        ctk.CTkLabel(form, text="Сумма").grid(row=0, column=8, padx=(10, 4), pady=10)
        self.tx_amount_entry = ctk.CTkEntry(form, width=110, placeholder_text="0.00")
        self.tx_amount_entry.grid(row=0, column=9, padx=4, pady=10)

        ctk.CTkLabel(form, text="Дата").grid(row=0, column=10, padx=(10, 4), pady=10)
        self.tx_date_entry = ctk.CTkEntry(form, width=110, placeholder_text="ГГГГ-ММ-ДД")
        self.tx_date_entry.grid(row=0, column=11, padx=4, pady=10)

        ctk.CTkLabel(form, text="Описание").grid(row=0, column=12, padx=(10, 4), pady=10)
        self.tx_desc_entry = ctk.CTkEntry(form, width=190, placeholder_text="необязательно")
        self.tx_desc_entry.grid(row=0, column=13, padx=4, pady=10)

        ctk.CTkButton(form, text="Добавить операцию", width=160, command=self.on_add_transaction).grid(
            row=0, column=14, padx=(12, 10), pady=10
        )

        # --- Фильтры + экспорт ---
        filters = ctk.CTkFrame(master)
        filters.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))

        ctk.CTkLabel(filters, text="Счёт").grid(row=0, column=0, padx=(10, 4), pady=8)
        self.filter_account_menu = ctk.CTkOptionMenu(filters, values=["Все"], width=170)
        self.filter_account_menu.grid(row=0, column=1, padx=4, pady=8)

        ctk.CTkLabel(filters, text="Категория").grid(row=0, column=2, padx=(10, 4), pady=8)
        self.filter_category_menu = ctk.CTkOptionMenu(filters, values=["Все"], width=170)
        self.filter_category_menu.grid(row=0, column=3, padx=4, pady=8)

        ctk.CTkLabel(filters, text="Тип").grid(row=0, column=4, padx=(10, 4), pady=8)
        self.filter_type_menu = ctk.CTkOptionMenu(
            filters, values=["Все", "Расход", "Доход", "Перевод"], width=120
        )
        self.filter_type_menu.grid(row=0, column=5, padx=4, pady=8)

        ctk.CTkLabel(filters, text="С").grid(row=0, column=6, padx=(10, 4), pady=8)
        self.filter_from_entry = ctk.CTkEntry(filters, width=110, placeholder_text="ГГГГ-ММ-ДД")
        self.filter_from_entry.grid(row=0, column=7, padx=4, pady=8)

        ctk.CTkLabel(filters, text="По").grid(row=0, column=8, padx=(10, 4), pady=8)
        self.filter_to_entry = ctk.CTkEntry(filters, width=110, placeholder_text="ГГГГ-ММ-ДД")
        self.filter_to_entry.grid(row=0, column=9, padx=4, pady=8)

        ctk.CTkButton(filters, text="Применить", width=110, command=self.refresh_transactions).grid(
            row=0, column=10, padx=(10, 4), pady=8
        )
        ctk.CTkButton(
            filters, text="Сбросить", width=100, fg_color="gray40", command=self.on_reset_filters
        ).grid(row=0, column=11, padx=4, pady=8)
        ctk.CTkButton(
            filters, text="Экспорт в CSV", width=140, command=self.on_export_csv
        ).grid(row=0, column=12, padx=(10, 10), pady=8)

        # --- Таблица операций ---
        self.tx_table = ctk.CTkScrollableFrame(master, label_text="Операции")
        self.tx_table.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 8))
        self.tx_table.grid_columnconfigure(0, weight=1)

        # --- Блок регулярных шаблонов ---
        self._build_templates_frame(master)

    def _build_templates_frame(self, master: ctk.CTkFrame) -> None:
        frame = ctk.CTkFrame(master)
        frame.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 4))
        frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            frame,
            text="Регулярные шаблоны: быстрое применение (POST /templates/{id}/apply)",
            font=ctk.CTkFont(weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(8, 2))

        create = ctk.CTkFrame(frame)
        create.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 8))

        ctk.CTkLabel(create, text="Название").grid(row=0, column=0, padx=(6, 4), pady=6)
        self.tmpl_name_entry = ctk.CTkEntry(create, width=160, placeholder_text="Аренда")
        self.tmpl_name_entry.grid(row=0, column=1, padx=4, pady=6)

        ctk.CTkLabel(create, text="Тип").grid(row=0, column=2, padx=(10, 4), pady=6)
        self.tmpl_type_menu = ctk.CTkOptionMenu(
            create,
            values=list(TX_TYPE_LABELS.values()),
            width=110,
            command=lambda _=None: self._on_tmpl_type_changed(),
        )
        self.tmpl_type_menu.grid(row=0, column=3, padx=4, pady=6)

        ctk.CTkLabel(create, text="Счёт").grid(row=0, column=4, padx=(10, 4), pady=6)
        self.tmpl_account_menu = ctk.CTkOptionMenu(create, values=["—"], width=160)
        self.tmpl_account_menu.grid(row=0, column=5, padx=4, pady=6)

        ctk.CTkLabel(create, text="Получатель").grid(row=1, column=0, padx=(6, 4), pady=6)
        self.tmpl_target_menu = ctk.CTkOptionMenu(create, values=["—"], width=160)
        self.tmpl_target_menu.grid(row=1, column=1, padx=4, pady=6)

        ctk.CTkLabel(create, text="Категория").grid(row=1, column=2, padx=(10, 4), pady=6)
        self.tmpl_category_menu = ctk.CTkOptionMenu(create, values=["—"], width=160)
        self.tmpl_category_menu.grid(row=1, column=3, padx=4, pady=6)

        ctk.CTkLabel(create, text="Сумма").grid(row=1, column=4, padx=(10, 4), pady=6)
        self.tmpl_amount_entry = ctk.CTkEntry(create, width=110, placeholder_text="0.00")
        self.tmpl_amount_entry.grid(row=1, column=5, padx=4, pady=6)

        ctk.CTkLabel(create, text="Периодичность").grid(row=2, column=0, padx=(6, 4), pady=6)
        self.tmpl_interval_menu = ctk.CTkOptionMenu(
            create, values=list(INTERVAL_LABELS.values()), width=160
        )
        self.tmpl_interval_menu.grid(row=2, column=1, padx=4, pady=6)

        ctk.CTkLabel(create, text="След. запуск").grid(row=2, column=2, padx=(10, 4), pady=6)
        self.tmpl_date_entry = ctk.CTkEntry(create, width=130, placeholder_text="ГГГГ-ММ-ДД")
        self.tmpl_date_entry.grid(row=2, column=3, padx=4, pady=6)

        ctk.CTkButton(create, text="Создать шаблон", width=150, command=self.on_create_template).grid(
            row=2, column=4, columnspan=2, padx=10, pady=6, sticky="w"
        )

        self.tmpl_table = ctk.CTkScrollableFrame(frame, label_text="Шаблоны", height=130)
        self.tmpl_table.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 8))
        self.tmpl_table.grid_columnconfigure(0, weight=1)

    # ==========================================================================
    # Вкладка «Счета»
    # ==========================================================================

    def _build_accounts_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(1, weight=1)
        master.grid_rowconfigure(3, weight=1)

        # --- Форма счёта ---
        form = ctk.CTkFrame(master)
        form.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))

        ctk.CTkLabel(form, text="Название").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.acc_name_entry = ctk.CTkEntry(form, width=180, placeholder_text="Например, Карта")
        self.acc_name_entry.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(form, text="Тип").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.acc_type_menu = ctk.CTkOptionMenu(
            form, values=list(ACCOUNT_TYPE_LABELS.values()), width=150
        )
        self.acc_type_menu.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkLabel(form, text="Валюта").grid(row=0, column=4, padx=(10, 4), pady=10)
        self.acc_currency_entry = ctk.CTkEntry(form, width=80, placeholder_text="RUB")
        self.acc_currency_entry.insert(0, "RUB")
        self.acc_currency_entry.grid(row=0, column=5, padx=4, pady=10)

        ctk.CTkLabel(form, text="Остаток").grid(row=0, column=6, padx=(10, 4), pady=10)
        self.acc_balance_entry = ctk.CTkEntry(form, width=120, placeholder_text="0.00")
        self.acc_balance_entry.grid(row=0, column=7, padx=4, pady=10)

        ctk.CTkButton(form, text="Добавить счёт", width=150, command=self.on_add_account).grid(
            row=0, column=8, padx=(12, 10), pady=10
        )

        # --- Список счетов ---
        self.accounts_table = ctk.CTkScrollableFrame(master, label_text="Счета и балансы")
        self.accounts_table.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 8))
        self.accounts_table.grid_columnconfigure(0, weight=1)

        # --- Форма категории ---
        cat_form = ctk.CTkFrame(master)
        cat_form.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 8))

        ctk.CTkLabel(cat_form, text="Новая категория").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.cat_name_entry = ctk.CTkEntry(cat_form, width=200, placeholder_text="Например, Продукты")
        self.cat_name_entry.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(cat_form, text="Тип").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.cat_type_menu = ctk.CTkOptionMenu(
            cat_form, values=list(CATEGORY_TYPE_LABELS.values()), width=140
        )
        self.cat_type_menu.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkButton(cat_form, text="Добавить категорию", width=180, command=self.on_add_category).grid(
            row=0, column=4, padx=(12, 10), pady=10
        )

        # --- Список категорий ---
        self.categories_table = ctk.CTkScrollableFrame(master, label_text="Категории")
        self.categories_table.grid(row=3, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.categories_table.grid_columnconfigure(0, weight=1)

    # ==========================================================================
    # Вкладка «Бюджеты»
    # ==========================================================================

    def _build_budgets_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(2, weight=1)

        # --- Выбор месяца ---
        month_frame = ctk.CTkFrame(master)
        month_frame.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))

        ctk.CTkLabel(month_frame, text="Месяц (ГГГГ-ММ)").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.budget_month_entry = ctk.CTkEntry(month_frame, width=120, placeholder_text="2026-12")
        self.budget_month_entry.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkButton(month_frame, text="Загрузить месяц", width=150, command=self.refresh_budgets).grid(
            row=0, column=2, padx=(10, 10), pady=10
        )
        ctk.CTkLabel(
            month_frame, text="Цвет: зелёный < 80%, жёлтый 80–100%, красный > 100%",
            text_color=("gray30", "gray70"), font=ctk.CTkFont(size=12),
        ).grid(row=0, column=3, padx=(10, 10), pady=10)

        # --- Форма бюджета (создание/редактирование) ---
        form = ctk.CTkFrame(master)
        form.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))

        ctk.CTkLabel(form, text="Категория расходов").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.budget_category_menu = ctk.CTkOptionMenu(form, values=["—"], width=200)
        self.budget_category_menu.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(form, text="Лимит").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.budget_limit_entry = ctk.CTkEntry(form, width=130, placeholder_text="0.00")
        self.budget_limit_entry.grid(row=0, column=3, padx=4, pady=10)

        self.budget_strict_switch = ctk.CTkSwitch(form, text="Строгий режим (is_strict)")
        self.budget_strict_switch.grid(row=0, column=4, padx=(10, 4), pady=10)

        self.budget_save_button = ctk.CTkButton(
            form, text="Создать бюджет", width=170, command=self.on_save_budget
        )
        self.budget_save_button.grid(row=0, column=5, padx=(12, 4), pady=10)
        self.budget_cancel_button = ctk.CTkButton(
            form, text="Отмена", width=90, fg_color="gray40", command=self.on_cancel_budget_edit
        )
        self.budget_cancel_button.grid(row=0, column=6, padx=(4, 10), pady=10)
        self.budget_cancel_button.grid_remove()

        # --- Список бюджетов с прогресс-барами ---
        self.budgets_table = ctk.CTkScrollableFrame(master, label_text="Лимиты месяца")
        self.budgets_table.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.budgets_table.grid_columnconfigure(0, weight=1)

    # ==========================================================================
    # Вкладка «Аналитика»
    # ==========================================================================

    def _build_analytics_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(2, weight=1)

        params = ctk.CTkFrame(master)
        params.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))

        ctk.CTkLabel(params, text="Месяц (ГГГГ-ММ)").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.analytics_month_entry = ctk.CTkEntry(params, width=120, placeholder_text="2026-12")
        self.analytics_month_entry.grid(row=0, column=1, padx=4, pady=10)
        ctk.CTkButton(params, text="Показать за месяц", width=160, command=self.on_show_month).grid(
            row=0, column=2, padx=(10, 4), pady=10
        )

        ctk.CTkLabel(params, text="или период: с").grid(row=1, column=0, padx=(10, 4), pady=10)
        self.analytics_from_entry = ctk.CTkEntry(params, width=120, placeholder_text="ГГГГ-ММ-ДД")
        self.analytics_from_entry.grid(row=1, column=1, padx=4, pady=10)
        ctk.CTkLabel(params, text="по").grid(row=1, column=2, padx=(4, 4), pady=10, sticky="e")
        self.analytics_to_entry = ctk.CTkEntry(params, width=120, placeholder_text="ГГГГ-ММ-ДД")
        self.analytics_to_entry.grid(row=1, column=3, padx=4, pady=10)
        ctk.CTkButton(params, text="Показать за период", width=170, command=self.on_show_period).grid(
            row=1, column=4, padx=(10, 10), pady=10
        )

        # --- Карточки итогов ---
        cards = ctk.CTkFrame(master)
        cards.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))
        for col in range(3):
            cards.grid_columnconfigure(col, weight=1)

        self.card_income = self._make_card(cards, 0, "Доходы")
        self.card_expense = self._make_card(cards, 1, "Расходы")
        self.card_net = self._make_card(cards, 2, "Чистый итог")

        # --- Таблица расходов по категориям ---
        self.analytics_table = ctk.CTkScrollableFrame(
            master, label_text="Расходы по категориям (₽ и %)"
        )
        self.analytics_table.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.analytics_table.grid_columnconfigure(0, weight=1)

    def _make_card(self, master: ctk.CTkFrame, column: int, title: str) -> ctk.CTkLabel:
        """Создать карточку-итог и вернуть её значение (CTkLabel)."""
        card = ctk.CTkFrame(master)
        card.grid(row=0, column=column, sticky="ew", padx=6, pady=6)
        ctk.CTkLabel(card, text=title, font=ctk.CTkFont(size=13)).pack(padx=10, pady=(8, 0))
        value = ctk.CTkLabel(card, text="—", font=ctk.CTkFont(size=20, weight="bold"))
        value.pack(padx=10, pady=(0, 8))
        return value

    # ==========================================================================
    # Вспомогательные методы UI
    # ==========================================================================

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _guard(self, action: Callable[[], None], success: str) -> None:
        """Выполнить действие с обработкой сетевых/доменных ошибок (UI не падает)."""
        try:
            action()
        except ApiError as exc:
            self._set_status(f"Ошибка: {exc.message}")
            messagebox.showerror("Ошибка", exc.message)
        except ValueError as exc:
            self._set_status(f"Проверка: {exc}")
            messagebox.showwarning("Проверка", str(exc))
        except Exception as exc:  # noqa: BLE001 - защита UI от падения
            self._set_status(f"Непредвиденная ошибка: {exc}")
            messagebox.showerror("Ошибка", str(exc))
        else:
            self._set_status(success)

    @staticmethod
    def _parse_amount(raw: str, field: str = "Сумма") -> float:
        text = (raw or "").strip().replace(",", ".")
        if not text:
            raise ValueError(f"Укажите {field.lower()}")
        try:
            value = float(text)
        except ValueError as exc:
            raise ValueError(f"{field} должна быть числом") from exc
        if value <= 0:
            raise ValueError(f"{field} должна быть больше нуля")
        return value

    @staticmethod
    def _parse_optional_date(raw: str, field: str = "Дата") -> str | None:
        text = (raw or "").strip()
        if not text:
            return None
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError as exc:
            raise ValueError(f"{field}: ожидается формат ГГГГ-ММ-ДД") from exc

    @staticmethod
    def _parse_month(raw: str) -> tuple[int, int] | None:
        text = (raw or "").strip()
        if not text:
            return None
        try:
            year_text, month_text = text.split("-")
            year, month = int(year_text), int(month_text)
        except ValueError as exc:
            raise ValueError("Месяц: ожидается формат ГГГГ-ММ") from exc
        if not 1 <= month <= 12:
            raise ValueError("Месяц: номер месяца должен быть в диапазоне 1-12")
        return year, month

    @staticmethod
    def _clear(frame: ctk.CTkScrollableFrame) -> None:
        for child in frame.winfo_children():
            child.destroy()

    @staticmethod
    def _set_options(menu: ctk.CTkOptionMenu, options: dict[str, int], placeholder: str = "—") -> None:
        """Безопасно обновить значения выпадающего списка."""
        values = list(options.keys()) or [placeholder]
        menu.configure(values=values)
        if menu.get() not in values:
            menu.set(values[0])

    def _resolve(self, menu: ctk.CTkOptionMenu, options: dict[str, int]) -> int | None:
        """Получить id по текущей подписи списка (None, если выбрана заглушка)."""
        return options.get(menu.get())

    def _budget_notice(self, usage: dict[str, Any] | None) -> str | None:
        """Текст предупреждения по бюджету для ответа операции (или None)."""
        if not usage:
            return None
        status = usage.get("status")
        if status == "warning":
            return f"{usage.get('warning') or 'Достигнуто 80% лимита'} ({_fmt_percent(usage.get('usage_percent'))})"
        if status == "exceeded":
            return (
                f"Превышение лимита: {_fmt_percent(usage.get('usage_percent'))} "
                f"(потрачено {_fmt_money(usage.get('spent'))} из {_fmt_money(usage.get('limit_amount'))})"
            )
        return None

    # ==========================================================================
    # Загрузка данных
    # ==========================================================================

    def refresh_all(self) -> None:
        self.refresh_accounts()
        self.refresh_categories()
        self.refresh_templates()
        self.refresh_transactions()

    def refresh_accounts(self) -> None:
        def load() -> None:
            self._accounts = self.client.list_accounts()
            self._rebuild_account_options()
            self._render_accounts_table()

        self._guard(load, "Счета обновлены")

    def refresh_categories(self) -> None:
        def load() -> None:
            self._categories = self.client.list_categories()
            self._rebuild_category_options()
            self._render_categories_table()

        self._guard(load, "Категории обновлены")

    def refresh_transactions(self) -> None:
        def load() -> None:
            self._transactions = self.client.list_transactions(**self._collect_filters())
            self._render_transactions_table()

        self._guard(load, "Операции обновлены")

    def refresh_templates(self) -> None:
        def load() -> None:
            self._templates = self.client.list_templates()
            self._render_templates_table()

        self._guard(load, "Шаблоны обновлены")

    def refresh_budgets(self) -> None:
        def load() -> None:
            period = self._parse_month(self.budget_month_entry.get())
            if period is None:
                self._budgets = self.client.list_budgets()
            else:
                month_text = f"{period[0]:04d}-{period[1]:02d}"
                self._budgets = self.client.list_budgets(month=month_text)
            self._render_budgets_table()

        self._guard(load, "Бюджеты обновлены")

    # ==========================================================================
    # Опции выпадающих списков
    # ==========================================================================

    def _rebuild_account_options(self) -> None:
        self._account_options = {
            f"#{acc['id']} {acc['name']}": acc["id"] for acc in self._accounts
        }
        for menu in (self.tx_account_menu, self.tx_target_menu, self.tmpl_account_menu, self.tmpl_target_menu):
            self._set_options(menu, self._account_options)

        current = self.filter_account_menu.get()
        values = ["Все", *self._account_options.keys()]
        self.filter_account_menu.configure(values=values or ["Все"])
        self.filter_account_menu.set(current if current in values else "Все")

    def _rebuild_category_options(self) -> None:
        self._all_category_options = {
            f"#{cat['id']} {cat['name']} ({CATEGORY_TYPE_LABELS.get(cat['type'], cat['type'])})": cat["id"]
            for cat in self._categories
        }
        self._expense_category_options = {
            f"#{cat['id']} {cat['name']}": cat["id"]
            for cat in self._categories
            if cat["type"] == "expense"
        }
        self._income_category_options = {
            f"#{cat['id']} {cat['name']}": cat["id"]
            for cat in self._categories
            if cat["type"] == "income"
        }

        self._set_options(self.budget_category_menu, self._expense_category_options)
        self._set_options(self.tmpl_category_menu, self._all_category_options)

        current = self.filter_category_menu.get()
        values = ["Все", *self._all_category_options.keys()]
        self.filter_category_menu.configure(values=values or ["Все"])
        self.filter_category_menu.set(current if current in values else "Все")

        self._refresh_tx_category_options()

    def _refresh_tx_category_options(self) -> None:
        tx_type = TX_LABEL_TO_TYPE.get(self.tx_type_menu.get(), "expense")
        if tx_type == "income":
            self._set_options(self.tx_category_menu, self._income_category_options)
        else:
            self._set_options(self.tx_category_menu, self._expense_category_options)

    def _on_tx_type_changed(self) -> None:
        tx_type = TX_LABEL_TO_TYPE.get(self.tx_type_menu.get(), "expense")
        if tx_type == "transfer":
            self.tx_category_menu.configure(state="disabled")
            self.tx_target_menu.configure(state="normal")
        else:
            self.tx_category_menu.configure(state="normal")
            self.tx_target_menu.configure(state="disabled")
            self._refresh_tx_category_options()

    def _on_tmpl_type_changed(self) -> None:
        tx_type = TX_LABEL_TO_TYPE.get(self.tmpl_type_menu.get(), "expense")
        if tx_type == "transfer":
            self.tmpl_category_menu.configure(state="disabled")
            self.tmpl_target_menu.configure(state="normal")
        else:
            self.tmpl_category_menu.configure(state="normal")
            self.tmpl_target_menu.configure(state="disabled")

    # ==========================================================================
    # Отрисовка таблиц
    # ==========================================================================

    @staticmethod
    def _header(frame: ctk.CTkScrollableFrame, titles: list[str]) -> None:
        for col, title in enumerate(titles):
            ctk.CTkLabel(
                frame, text=title, font=ctk.CTkFont(weight="bold"), anchor="w"
            ).grid(row=0, column=col, sticky="w", padx=ROW_PADX, pady=4)

    def _render_accounts_table(self) -> None:
        self._clear(self.accounts_table)
        self._header(self.accounts_table, ["Название", "Тип", "Валюта", "Баланс", "Статус", ""])
        for row, acc in enumerate(self._accounts, start=1):
            cells = [
                acc["name"],
                ACCOUNT_TYPE_LABELS.get(acc["type"], acc["type"]),
                acc.get("currency", ""),
                _fmt_money(acc.get("balance")),
                "активен" if acc.get("is_active") else "архив",
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.accounts_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=ROW_PADX, pady=ROW_PADY
                )
            ctk.CTkButton(
                self.accounts_table, text="Удалить", width=90, fg_color="#c0392b",
                hover_color="#922b21",
                command=lambda aid=acc["id"], aname=acc["name"]: self.on_delete_account(aid, aname),
            ).grid(row=row, column=5, padx=ROW_PADX, pady=ROW_PADY)

    def _render_categories_table(self) -> None:
        self._clear(self.categories_table)
        self._header(self.categories_table, ["Название", "Тип", "Статус", ""])
        for row, cat in enumerate(self._categories, start=1):
            cells = [
                cat["name"],
                CATEGORY_TYPE_LABELS.get(cat["type"], cat["type"]),
                "активна" if cat.get("is_active") else "архив",
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.categories_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=ROW_PADX, pady=ROW_PADY
                )
            ctk.CTkButton(
                self.categories_table, text="Удалить", width=90, fg_color="#c0392b",
                hover_color="#922b21",
                command=lambda cid=cat["id"], cname=cat["name"]: self.on_delete_category(cid, cname),
            ).grid(row=row, column=3, padx=ROW_PADX, pady=ROW_PADY)

    def _render_transactions_table(self) -> None:
        self._clear(self.tx_table)
        self._header(
            self.tx_table, ["Дата", "Тип", "Счёт", "Категория/Получатель", "Сумма", "Описание", ""]
        )
        accounts = {acc["id"]: acc["name"] for acc in self._accounts}
        categories = {cat["id"]: cat["name"] for cat in self._categories}

        for row, tx in enumerate(self._transactions, start=1):
            if tx["type"] == "transfer":
                target = accounts.get(tx.get("target_account_id"), "?")
                account_text = f"{accounts.get(tx['account_id'], '?')} → {target}"
                category_text = "—"
            else:
                account_text = accounts.get(tx["account_id"], "?")
                category_text = categories.get(tx.get("category_id"), "—")
            occurred = str(tx.get("occurred_at", ""))[:19].replace("T", " ")
            cells = [
                occurred,
                TX_TYPE_LABELS.get(tx["type"], tx["type"]),
                account_text,
                category_text,
                _fmt_money(tx.get("amount")),
                tx.get("description") or "",
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.tx_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=ROW_PADX, pady=ROW_PADY
                )
            ctk.CTkButton(
                self.tx_table, text="Удалить", width=90, fg_color="#c0392b", hover_color="#922b21",
                command=lambda tid=tx["id"]: self.on_delete_transaction(tid),
            ).grid(row=row, column=6, padx=ROW_PADX, pady=ROW_PADY)

    def _render_templates_table(self) -> None:
        self._clear(self.tmpl_table)
        self._header(self.tmpl_table, ["Название", "Тип", "Сумма", "Периодичность", "След. запуск", ""])
        for row, tpl in enumerate(self._templates, start=1):
            cells = [
                tpl["name"],
                TX_TYPE_LABELS.get(tpl["type"], tpl["type"]),
                _fmt_money(tpl.get("amount")),
                INTERVAL_LABELS.get(tpl.get("interval"), tpl.get("interval", "")),
                str(tpl.get("next_run_date", "")),
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.tmpl_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=ROW_PADX, pady=ROW_PADY
                )
            actions = ctk.CTkFrame(self.tmpl_table, fg_color="transparent")
            actions.grid(row=row, column=5, sticky="w", padx=ROW_PADX, pady=ROW_PADY)
            ctk.CTkButton(
                actions, text="Применить", width=100,
                command=lambda tid=tpl["id"], tname=tpl["name"]: self.on_apply_template(tid, tname),
            ).pack(side="left", padx=(0, 6))
            ctk.CTkButton(
                actions, text="Удалить", width=90, fg_color="#c0392b", hover_color="#922b21",
                command=lambda tid=tpl["id"]: self.on_delete_template(tid),
            ).pack(side="left")

    def _render_budgets_table(self) -> None:
        self._clear(self.budgets_table)
        categories = {cat["id"]: cat["name"] for cat in self._categories}
        if not self._budgets:
            ctk.CTkLabel(
                self.budgets_table,
                text="Лимиты за выбранный месяц не найдены. Создайте бюджет выше.",
                anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=ROW_PADX, pady=8)
            return

        for row, budget in enumerate(self._budgets):
            card = ctk.CTkFrame(self.budgets_table)
            card.grid(row=row, column=0, sticky="ew", padx=4, pady=4)
            card.grid_columnconfigure(2, weight=1)

            name = categories.get(budget["category_id"], f"#{budget['category_id']}")
            status = budget.get("status", "ok")
            percent = float(budget.get("usage_percent") or 0)

            strict_mark = " (строгий)" if budget.get("is_strict") else ""
            ctk.CTkLabel(
                card, text=f"{name}{strict_mark}", anchor="w", font=ctk.CTkFont(weight="bold")
            ).grid(row=0, column=0, sticky="w", padx=10, pady=(8, 0))
            ctk.CTkLabel(
                card,
                text=f"{_fmt_money(budget.get('spent'))} из {_fmt_money(budget.get('limit_amount'))}",
                anchor="w",
            ).grid(row=0, column=1, sticky="w", padx=10, pady=(8, 0))

            bar = ctk.CTkProgressBar(card, height=16)
            bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(4, 8))
            bar.set(max(0.0, min(percent / 100.0, 1.0)))
            bar.configure(progress_color=PROGRESS_COLORS.get(status, "#2ecc71"))

            ctk.CTkLabel(
                card,
                text=f"{_fmt_percent(percent)} · {STATUS_LABELS.get(status, status)}"
                + (f" · {budget['warning']}" if budget.get("warning") else ""),
                anchor="w",
            ).grid(row=0, column=2, sticky="w", padx=10, pady=(8, 0))

            actions = ctk.CTkFrame(card, fg_color="transparent")
            actions.grid(row=0, column=3, rowspan=2, padx=10, pady=8, sticky="e")
            ctk.CTkButton(
                actions, text="Изменить", width=100,
                command=lambda b=budget: self.on_edit_budget(b),
            ).pack(side="left", padx=(0, 6))
            ctk.CTkButton(
                actions, text="Удалить", width=90, fg_color="#c0392b", hover_color="#922b21",
                command=lambda bid=budget["id"]: self.on_delete_budget(bid),
            ).pack(side="left")

    # ==========================================================================
    # Действия: операции
    # ==========================================================================

    def _collect_filters(self) -> dict[str, Any]:
        filters: dict[str, Any] = {}
        account_id = self._resolve(self.filter_account_menu, self._account_options)
        if account_id is not None:
            filters["account_id"] = account_id
        category_id = self._resolve(self.filter_category_menu, self._all_category_options)
        if category_id is not None:
            filters["category_id"] = category_id
        type_label = self.filter_type_menu.get()
        if type_label in TX_LABEL_TO_TYPE:
            filters["type"] = TX_LABEL_TO_TYPE[type_label]
        date_from = self._parse_optional_date(self.filter_from_entry.get(), "Дата «С»")
        date_to = self._parse_optional_date(self.filter_to_entry.get(), "Дата «По»")
        if date_from:
            filters["date_from"] = date_from
        if date_to:
            filters["date_to"] = date_to
        return filters

    def on_reset_filters(self) -> None:
        self.filter_account_menu.set("Все")
        self.filter_category_menu.set("Все")
        self.filter_type_menu.set("Все")
        self.filter_from_entry.delete(0, tk.END)
        self.filter_to_entry.delete(0, tk.END)
        self.refresh_transactions()

    def on_add_transaction(self) -> None:
        account_id = self._resolve(self.tx_account_menu, self._account_options)
        if account_id is None:
            messagebox.showwarning("Проверка", "Сначала создайте счёт на вкладке «Счета»")
            return
        tx_type = TX_LABEL_TO_TYPE.get(self.tx_type_menu.get(), "expense")
        try:
            amount = self._parse_amount(self.tx_amount_entry.get())
            occurred_at = self._parse_optional_date(self.tx_date_entry.get(), "Дата")
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return

        payload: dict[str, Any] = {"account_id": account_id, "type": tx_type, "amount": amount}
        if occurred_at:
            payload["occurred_at"] = occurred_at
        description = self.tx_desc_entry.get().strip()
        if description:
            payload["description"] = description

        if tx_type == "transfer":
            target_id = self._resolve(self.tx_target_menu, self._account_options)
            if target_id is None:
                messagebox.showwarning("Проверка", "Укажите счёт-получатель")
                return
            if target_id == account_id:
                messagebox.showwarning("Проверка", "Счёт-источник и получатель совпадают")
                return
            transfer_payload = {
                "from_account_id": account_id,
                "to_account_id": target_id,
                "amount": amount,
            }
            if description:
                transfer_payload["description"] = description
            if occurred_at:
                transfer_payload["occurred_at"] = occurred_at

            def act() -> None:
                self.client.create_transfer(transfer_payload)
                self.tx_amount_entry.delete(0, tk.END)
                self.tx_desc_entry.delete(0, tk.END)
                self.refresh_accounts()
                self.refresh_transactions()

            self._guard(act, "Перевод выполнен")
            return

        category_id = self._resolve(self.tx_category_menu, self._all_category_options)
        if category_id is None:
            pool = self._income_category_options if tx_type == "income" else self._expense_category_options
            if pool:
                messagebox.showwarning("Проверка", "Выберите категорию")
                return
        if category_id is not None:
            payload["category_id"] = category_id

        def act() -> None:
            created = self.client.create_transaction(payload)
            self.tx_amount_entry.delete(0, tk.END)
            self.tx_desc_entry.delete(0, tk.END)
            self.refresh_accounts()
            self.refresh_transactions()
            notice = self._budget_notice(created.get("budget"))
            if notice:
                messagebox.showinfo("Бюджет", notice)

        self._guard(act, "Операция добавлена")

    def on_delete_transaction(self, transaction_id: int) -> None:
        if not messagebox.askyesno("Удаление", f"Удалить операцию #{transaction_id}?"):
            return

        def act() -> None:
            self.client.delete_transaction(transaction_id)
            self.refresh_accounts()
            self.refresh_transactions()

        self._guard(act, f"Операция #{transaction_id} удалена")

    def on_export_csv(self) -> None:
        try:
            filters = self._collect_filters()
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return

        path = filedialog.asksaveasfilename(
            title="Сохранить операции в CSV",
            defaultextension=".csv",
            initialfile="transactions.csv",
            filetypes=[("CSV-файл", "*.csv"), ("Все файлы", "*.*")],
        )
        if not path:
            self._set_status("Экспорт отменён")
            return

        def act() -> None:
            data = self.client.export_transactions_csv(**filters)
            with open(path, "wb") as handle:
                handle.write(data)

        self._guard(act, f"Экспортировано в {path}")

    # ==========================================================================
    # Действия: шаблоны
    # ==========================================================================

    def on_create_template(self) -> None:
        name = self.tmpl_name_entry.get().strip()
        if not name:
            messagebox.showwarning("Проверка", "Укажите название шаблона")
            return
        account_id = self._resolve(self.tmpl_account_menu, self._account_options)
        if account_id is None:
            messagebox.showwarning("Проверка", "Выберите счёт")
            return
        tx_type = TX_LABEL_TO_TYPE.get(self.tmpl_type_menu.get(), "expense")
        try:
            amount = self._parse_amount(self.tmpl_amount_entry.get(), "Сумма шаблона")
            run_date = self._parse_optional_date(self.tmpl_date_entry.get(), "Дата следующего запуска")
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return
        if not run_date:
            messagebox.showwarning("Проверка", "Укажите дату следующего запуска")
            return

        payload: dict[str, Any] = {
            "name": name,
            "account_id": account_id,
            "type": tx_type,
            "amount": amount,
            "interval": INTERVAL_LABEL_TO_VALUE.get(self.tmpl_interval_menu.get(), "monthly"),
            "next_run_date": run_date,
            "is_active": True,
        }
        if tx_type == "transfer":
            target_id = self._resolve(self.tmpl_target_menu, self._account_options)
            if target_id is None:
                messagebox.showwarning("Проверка", "Для шаблона-перевода укажите получателя")
                return
            payload["target_account_id"] = target_id
        else:
            category_id = self._resolve(self.tmpl_category_menu, self._all_category_options)
            if category_id is not None:
                payload["category_id"] = category_id

        def act() -> None:
            self.client.create_template(payload)
            self.tmpl_name_entry.delete(0, tk.END)
            self.tmpl_amount_entry.delete(0, tk.END)
            self.tmpl_date_entry.delete(0, tk.END)
            self.refresh_templates()

        self._guard(act, f"Шаблон «{name}» создан")

    def on_apply_template(self, template_id: int, name: str) -> None:
        def act() -> None:
            created = self.client.apply_template(template_id)
            self.refresh_accounts()
            self.refresh_transactions()
            notice = self._budget_notice(created.get("budget") if isinstance(created, dict) else None)
            self._set_status(f"Шаблон «{name}» применён")
            if notice:
                messagebox.showinfo("Бюджет", notice)

        self._guard(act, f"Шаблон «{name}» применён")

    def on_delete_template(self, template_id: int) -> None:
        if not messagebox.askyesno("Удаление", f"Удалить шаблон #{template_id}?"):
            return

        def act() -> None:
            self.client.delete_template(template_id)
            self.refresh_templates()

        self._guard(act, f"Шаблон #{template_id} удалён")

    # ==========================================================================
    # Действия: счета и категории
    # ==========================================================================

    def on_add_account(self) -> None:
        name = self.acc_name_entry.get().strip()
        if not name:
            messagebox.showwarning("Проверка", "Укажите название счёта")
            return
        label_to_value = {v: k for k, v in ACCOUNT_TYPE_LABELS.items()}
        account_type = label_to_value.get(self.acc_type_menu.get(), "cash")
        currency = (self.acc_currency_entry.get().strip() or "RUB").upper()
        raw_balance = self.acc_balance_entry.get().strip()
        try:
            balance = float(raw_balance.replace(",", ".")) if raw_balance else 0.0
        except ValueError:
            messagebox.showwarning("Проверка", "Начальный баланс должен быть числом")
            return
        if balance < 0:
            messagebox.showwarning("Проверка", "Начальный баланс не может быть отрицательным")
            return

        def act() -> None:
            self.client.create_account(
                {
                    "name": name,
                    "type": account_type,
                    "currency": currency,
                    "initial_balance": balance,
                }
            )
            self.acc_name_entry.delete(0, tk.END)
            self.acc_balance_entry.delete(0, tk.END)
            self.refresh_accounts()

        self._guard(act, f"Счёт «{name}» создан")

    def on_delete_account(self, account_id: int, name: str) -> None:
        if not messagebox.askyesno("Удаление", f"Удалить счёт «{name}»?"):
            return

        def act() -> None:
            self.client.delete_account(account_id)
            self.refresh_accounts()
            self.refresh_transactions()

        self._guard(act, f"Счёт «{name}» удалён")

    def on_add_category(self) -> None:
        name = self.cat_name_entry.get().strip()
        if not name:
            messagebox.showwarning("Проверка", "Укажите название категории")
            return
        label_to_value = {v: k for k, v in CATEGORY_TYPE_LABELS.items()}
        category_type = label_to_value.get(self.cat_type_menu.get(), "expense")

        def act() -> None:
            self.client.create_category({"name": name, "type": category_type})
            self.cat_name_entry.delete(0, tk.END)
            self.refresh_categories()

        self._guard(act, f"Категория «{name}» создана")

    def on_delete_category(self, category_id: int, name: str) -> None:
        if not messagebox.askyesno("Удаление", f"Удалить категорию «{name}»?"):
            return

        def act() -> None:
            self.client.delete_category(category_id)
            self.refresh_categories()

        self._guard(act, f"Категория «{name}» удалена")

    # ==========================================================================
    # Действия: бюджеты
    # ==========================================================================

    def on_save_budget(self) -> None:
        try:
            period = self._parse_month(self.budget_month_entry.get())
            limit_amount = self._parse_amount(self.budget_limit_entry.get(), "Лимит")
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return
        if period is None:
            messagebox.showwarning("Проверка", "Укажите месяц в формате ГГГГ-ММ")
            return
        year, month = period
        is_strict = bool(self.budget_strict_switch.get())

        if self._editing_budget_id is not None:
            budget_id = self._editing_budget_id

            def act() -> None:
                self.client.update_budget(budget_id, {"limit_amount": limit_amount, "is_strict": is_strict})
                self.on_cancel_budget_edit()
                self.refresh_budgets()

            self._guard(act, "Бюджет обновлён")
            return

        category_id = self._resolve(self.budget_category_menu, self._expense_category_options)
        if category_id is None:
            messagebox.showwarning("Проверка", "Выберите категорию расходов")
            return

        def act() -> None:
            self.client.create_budget(
                {
                    "category_id": category_id,
                    "year": year,
                    "month": month,
                    "limit_amount": limit_amount,
                    "is_strict": is_strict,
                }
            )
            self.budget_limit_entry.delete(0, tk.END)
            self.budget_strict_switch.deselect()
            self.refresh_budgets()

        self._guard(act, "Бюджет создан")

    def on_edit_budget(self, budget: dict[str, Any]) -> None:
        self._editing_budget_id = budget["id"]
        self.budget_month_entry.delete(0, tk.END)
        self.budget_month_entry.insert(0, f"{budget['year']:04d}-{budget['month']:02d}")
        self.budget_limit_entry.delete(0, tk.END)
        self.budget_limit_entry.insert(0, f"{float(budget['limit_amount']):.2f}")
        if budget.get("is_strict"):
            self.budget_strict_switch.select()
        else:
            self.budget_strict_switch.deselect()
        self.budget_category_menu.configure(state="disabled")
        self.budget_save_button.configure(text="Сохранить")
        self.budget_cancel_button.grid()
        self._set_status(f"Редактирование бюджета #{budget['id']} (категория и период не меняются)")

    def on_cancel_budget_edit(self) -> None:
        self._editing_budget_id = None
        self.budget_category_menu.configure(state="normal")
        self.budget_save_button.configure(text="Создать бюджет")
        self.budget_cancel_button.grid_remove()
        self.budget_limit_entry.delete(0, tk.END)
        self.budget_strict_switch.deselect()
        self._set_status("Готово")

    def on_delete_budget(self, budget_id: int) -> None:
        if not messagebox.askyesno("Удаление", f"Удалить бюджет #{budget_id}?"):
            return

        def act() -> None:
            self.client.delete_budget(budget_id)
            if self._editing_budget_id == budget_id:
                self.on_cancel_budget_edit()
            self.refresh_budgets()

        self._guard(act, f"Бюджет #{budget_id} удалён")

    # ==========================================================================
    # Действия: аналитика
    # ==========================================================================

    def on_show_month(self) -> None:
        try:
            period = self._parse_month(self.analytics_month_entry.get())
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return
        if period is None:
            messagebox.showwarning("Проверка", "Укажите месяц в формате ГГГГ-ММ")
            return
        month_text = f"{period[0]:04d}-{period[1]:02d}"

        def act() -> None:
            summary = self.client.analytics_summary(month=month_text)
            self._render_analytics(summary)

        self._guard(act, f"Аналитика за {month_text}")

    def on_show_period(self) -> None:
        try:
            date_from = self._parse_optional_date(self.analytics_from_entry.get(), "Дата «С»")
            date_to = self._parse_optional_date(self.analytics_to_entry.get(), "Дата «По»")
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return
        if not date_from and not date_to:
            messagebox.showwarning("Проверка", "Укажите хотя бы одну границу периода")
            return

        def act() -> None:
            summary = self.client.analytics_summary(date_from=date_from, date_to=date_to)
            self._render_analytics(summary)

        self._guard(act, "Аналитика за период")

    def _render_analytics(self, summary: dict[str, Any]) -> None:
        self.card_income.configure(text=_fmt_money(summary.get("total_income")))
        self.card_expense.configure(text=_fmt_money(summary.get("total_expense")))
        self.card_net.configure(text=_fmt_money(summary.get("net")))

        self._clear(self.analytics_table)
        self._header(self.analytics_table, ["Категория", "Сумма", "Доля"])
        breakdown = summary.get("expense_by_category") or []
        if not breakdown:
            ctk.CTkLabel(
                self.analytics_table, text="Расходов за период нет", anchor="w"
            ).grid(row=1, column=0, sticky="w", padx=ROW_PADX, pady=8)
            return
        for row, item in enumerate(breakdown, start=1):
            cells = [
                item.get("category_name") or "Без категории",
                _fmt_money(item.get("amount")),
                _fmt_percent(item.get("share_percent")),
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.analytics_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=ROW_PADX, pady=ROW_PADY
                )

    # --- Завершение -------------------------------------------------------------

    def _on_close(self) -> None:
        if self._owns_client:
            self.client.close()
        self.destroy()


def run_ui() -> None:
    """Запустить десктопное окно (блокирующий вызов mainloop)."""
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")
    MainWindow().mainloop()
