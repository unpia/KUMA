"""Десктоп-интерфейс (CustomTkinter): вкладки «Операции» и «Счета».

Строгий утилитарный дизайн без браузера: UI общается с локальным backend
строго через HTTP (ui.api_client.ApiClient).
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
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


def _fmt_money(value: Any) -> str:
    """Отформатировать денежное значение из JSON (число или строка)."""
    try:
        return f"{float(value):,.2f} ₽".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


class MainWindow(ctk.CTk):
    """Главное окно приложения."""

    def __init__(self, client: ApiClient | None = None) -> None:
        super().__init__()
        self.client = client or ApiClient()
        self._owns_client = client is None

        self._accounts: list[dict[str, Any]] = []
        self._categories: list[dict[str, Any]] = []
        self._account_options: dict[str, int] = {}
        self._category_options: dict[str, int] = {}

        self.title("Платформа учёта расходов и бюджетов")
        self.geometry("1040x700")
        self.minsize(880, 560)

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
            header,
            text="Платформа учёта расходов",
            font=ctk.CTkFont(size=18, weight="bold"),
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
        self.tabs.add("Операции")
        self.tabs.add("Счета")

        self._build_operations_tab(self.tabs.tab("Операции"))
        self._build_accounts_tab(self.tabs.tab("Счета"))

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="Готово")
        ctk.CTkLabel(
            self, textvariable=self.status_var, anchor="w", font=ctk.CTkFont(size=12)
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 8))

    # --- Вкладка «Счета» --------------------------------------------------------

    def _build_accounts_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(2, weight=1)

        form = ctk.CTkFrame(master)
        form.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))
        for col in range(9):
            form.grid_columnconfigure(col, weight=0)
        form.grid_columnconfigure(8, weight=1)

        ctk.CTkLabel(form, text="Название").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.acc_name_entry = ctk.CTkEntry(form, width=180, placeholder_text="Например, Карта")
        self.acc_name_entry.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(form, text="Тип").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.acc_type_menu = ctk.CTkOptionMenu(
            form, values=list(ACCOUNT_TYPE_LABELS.values()), width=140
        )
        self.acc_type_menu.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkLabel(form, text="Остаток").grid(row=0, column=4, padx=(10, 4), pady=10)
        self.acc_balance_entry = ctk.CTkEntry(form, width=120, placeholder_text="0.00")
        self.acc_balance_entry.grid(row=0, column=5, padx=4, pady=10)

        ctk.CTkButton(form, text="Добавить счёт", width=140, command=self.on_add_account).grid(
            row=0, column=6, padx=(12, 10), pady=10
        )
        ctk.CTkButton(
            form, text="Обновить", width=100, fg_color="gray40", command=self.refresh_accounts
        ).grid(row=0, column=7, padx=(0, 10), pady=10)

        self.accounts_table = ctk.CTkScrollableFrame(master, label_text="Счета и балансы")
        self.accounts_table.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.accounts_table.grid_columnconfigure(0, weight=1)

    # --- Вкладка «Операции» -----------------------------------------------------

    def _build_operations_tab(self, master: ctk.CTkFrame) -> None:
        master.grid_columnconfigure(0, weight=1)
        master.grid_rowconfigure(2, weight=1)

        form = ctk.CTkFrame(master)
        form.grid(row=0, column=0, sticky="ew", padx=4, pady=(4, 8))
        form.grid_columnconfigure(10, weight=1)

        ctk.CTkLabel(form, text="Тип").grid(row=0, column=0, padx=(10, 4), pady=10)
        self.tx_type_menu = ctk.CTkOptionMenu(
            form,
            values=["Расход", "Доход"],
            width=110,
            command=lambda _=None: self._on_tx_type_changed(),
        )
        self.tx_type_menu.grid(row=0, column=1, padx=4, pady=10)

        ctk.CTkLabel(form, text="Счёт").grid(row=0, column=2, padx=(10, 4), pady=10)
        self.tx_account_menu = ctk.CTkOptionMenu(form, values=["—"], width=170)
        self.tx_account_menu.grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkLabel(form, text="Категория").grid(row=0, column=4, padx=(10, 4), pady=10)
        self.tx_category_menu = ctk.CTkOptionMenu(form, values=["—"], width=170)
        self.tx_category_menu.grid(row=0, column=5, padx=4, pady=10)

        ctk.CTkLabel(form, text="Сумма").grid(row=0, column=6, padx=(10, 4), pady=10)
        self.tx_amount_entry = ctk.CTkEntry(form, width=110, placeholder_text="0.00")
        self.tx_amount_entry.grid(row=0, column=7, padx=4, pady=10)

        ctk.CTkLabel(form, text="Описание").grid(row=0, column=8, padx=(10, 4), pady=10)
        self.tx_desc_entry = ctk.CTkEntry(form, width=200, placeholder_text="необязательно")
        self.tx_desc_entry.grid(row=0, column=9, padx=4, pady=10)

        ctk.CTkButton(form, text="Добавить операцию", width=160, command=self.on_add_transaction).grid(
            row=0, column=10, padx=(12, 10), pady=10, sticky="w"
        )

        filters = ctk.CTkFrame(master)
        filters.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 8))
        ctk.CTkLabel(filters, text="Фильтр по счёту").grid(row=0, column=0, padx=(10, 4), pady=8)
        self.filter_account_menu = ctk.CTkOptionMenu(
            filters, values=["Все"], width=180, command=lambda _=None: self.refresh_transactions()
        )
        self.filter_account_menu.grid(row=0, column=1, padx=4, pady=8)
        ctk.CTkLabel(filters, text="Тип").grid(row=0, column=2, padx=(14, 4), pady=8)
        self.filter_type_menu = ctk.CTkOptionMenu(
            filters, values=["Все", "Расход", "Доход", "Перевод"], width=130,
            command=lambda _=None: self.refresh_transactions(),
        )
        self.filter_type_menu.grid(row=0, column=3, padx=4, pady=8)
        ctk.CTkButton(
            filters, text="Обновить", width=100, fg_color="gray40", command=self.refresh_transactions
        ).grid(row=0, column=4, padx=(14, 10), pady=8)

        self.tx_table = ctk.CTkScrollableFrame(master, label_text="Последние операции")
        self.tx_table.grid(row=2, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.tx_table.grid_columnconfigure(0, weight=1)

    # --- Вспомогательные методы UI ---------------------------------------------

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _guard(self, action: Callable[[], None], success: str) -> None:
        """Выполнить действие с обработкой сетевых/доменных ошибок."""
        try:
            action()
        except ApiError as exc:
            self._set_status(f"Ошибка: {exc.message}")
            messagebox.showerror("Ошибка", exc.message)
        except Exception as exc:  # noqa: BLE001 - защита UI от падения
            self._set_status(f"Непредвиденная ошибка: {exc}")
            messagebox.showerror("Ошибка", str(exc))
        else:
            self._set_status(success)

    @staticmethod
    def _parse_amount(raw: str) -> float:
        text = (raw or "").strip().replace(",", ".")
        if not text:
            raise ValueError("Укажите сумму")
        try:
            value = float(text)
        except ValueError as exc:
            raise ValueError("Сумма должна быть числом") from exc
        if value <= 0:
            raise ValueError("Сумма должна быть больше нуля")
        return value

    # --- Загрузка данных --------------------------------------------------------

    def refresh_all(self) -> None:
        self.refresh_accounts()
        self.refresh_categories()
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
            self._on_tx_type_changed()

        self._guard(load, "Категории обновлены")

    def refresh_transactions(self) -> None:
        def load() -> None:
            filters: dict[str, Any] = {}
            acc_label = self.filter_account_menu.get()
            if acc_label in self._account_options:
                filters["account_id"] = self._account_options[acc_label]
            type_label = self.filter_type_menu.get()
            type_map = {"Расход": "expense", "Доход": "income", "Перевод": "transfer"}
            if type_label in type_map:
                filters["type"] = type_map[type_label]
            rows = self.client.list_transactions(**filters)
            self._render_transactions_table(rows)

        self._guard(load, "Операции обновлены")

    # --- Опции (выпадающие списки) ---------------------------------------------

    def _rebuild_account_options(self) -> None:
        options = {
            f"#{acc['id']} {acc['name']}": acc["id"] for acc in self._accounts
        }
        self._account_options = options
        values = list(options.keys())

        self.tx_account_menu.configure(values=values or ["—"])
        if values:
            self.tx_account_menu.set(values[0])
        else:
            self.tx_account_menu.set("—")

        current_filter = self.filter_account_menu.get()
        self.filter_account_menu.configure(values=["Все", *values])
        self.filter_account_menu.set(current_filter if current_filter in ["Все", *values] else "Все")

    def _on_tx_type_changed(self) -> None:
        """Перестроить список категорий под выбранный тип операции."""
        type_map = {"Расход": "expense", "Доход": "income"}
        category_type = type_map.get(self.tx_type_menu.get(), "expense")
        matching = [c for c in self._categories if c["type"] == category_type]
        options = {f"#{c['id']} {c['name']}": c["id"] for c in matching}
        self._category_options = options
        values = list(options.keys())
        self.tx_category_menu.configure(values=values or ["—"])
        self.tx_category_menu.set(values[0] if values else "—")

    # --- Отрисовка таблиц -------------------------------------------------------

    @staticmethod
    def _clear(frame: ctk.CTkScrollableFrame) -> None:
        for child in frame.winfo_children():
            child.destroy()

    def _render_accounts_table(self) -> None:
        self._clear(self.accounts_table)
        headers = ["Название", "Тип", "Валюта", "Баланс", "Статус"]
        for col, title in enumerate(headers):
            ctk.CTkLabel(
                self.accounts_table, text=title, font=ctk.CTkFont(weight="bold"), anchor="w"
            ).grid(row=0, column=col, sticky="w", padx=8, pady=4)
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
                    row=row, column=col, sticky="w", padx=8, pady=2
                )

    def _render_transactions_table(self, rows: list[dict[str, Any]]) -> None:
        self._clear(self.tx_table)
        headers = ["Дата", "Тип", "Счёт", "Категория", "Сумма", "Описание"]
        for col, title in enumerate(headers):
            ctk.CTkLabel(
                self.tx_table, text=title, font=ctk.CTkFont(weight="bold"), anchor="w"
            ).grid(row=0, column=col, sticky="w", padx=8, pady=4)

        accounts = {acc["id"]: acc["name"] for acc in self._accounts}
        categories = {cat["id"]: cat["name"] for cat in self._categories}
        type_labels = {"income": "Доход", "expense": "Расход", "transfer": "Перевод"}

        for row, tx in enumerate(rows, start=1):
            if tx["type"] == "transfer":
                target = accounts.get(tx.get("target_account_id"), "?")
                account_text = f"{accounts.get(tx['account_id'], '?')} → {target}"
            else:
                account_text = accounts.get(tx["account_id"], "?")
            occurred = str(tx.get("occurred_at", ""))[:19].replace("T", " ")
            cells = [
                occurred,
                type_labels.get(tx["type"], tx["type"]),
                account_text,
                categories.get(tx.get("category_id"), "—"),
                _fmt_money(tx.get("amount")),
                tx.get("description") or "",
            ]
            for col, text in enumerate(cells):
                ctk.CTkLabel(self.tx_table, text=str(text), anchor="w").grid(
                    row=row, column=col, sticky="w", padx=8, pady=2
                )

    # --- Действия ---------------------------------------------------------------

    def on_add_account(self) -> None:
        name = self.acc_name_entry.get().strip()
        if not name:
            messagebox.showwarning("Проверка", "Укажите название счёта")
            return

        label_to_value = {v: k for k, v in ACCOUNT_TYPE_LABELS.items()}
        account_type = label_to_value.get(self.acc_type_menu.get(), "cash")
        raw_balance = self.acc_balance_entry.get().strip()
        try:
            balance = float(raw_balance.replace(",", ".")) if raw_balance else 0.0
        except ValueError:
            messagebox.showwarning("Проверка", "Начальный баланс должен быть числом")
            return
        if balance < 0:
            messagebox.showwarning("Проверка", "Начальный баланс не может быть отрицательным")
            return

        def action() -> None:
            self.client.create_account(
                {
                    "name": name,
                    "type": account_type,
                    "initial_balance": balance,
                }
            )
            self.acc_name_entry.delete(0, tk.END)
            self.acc_balance_entry.delete(0, tk.END)
            self.refresh_accounts()

        self._guard(action, f"Счёт «{name}» создан")

    def on_add_transaction(self) -> None:
        acc_label = self.tx_account_menu.get()
        if acc_label not in self._account_options:
            messagebox.showwarning("Проверка", "Сначала создайте счёт")
            return
        try:
            amount = self._parse_amount(self.tx_amount_entry.get())
        except ValueError as exc:
            messagebox.showwarning("Проверка", str(exc))
            return

        type_map = {"Расход": "expense", "Доход": "income"}
        tx_type = type_map.get(self.tx_type_menu.get(), "expense")

        payload: dict[str, Any] = {
            "account_id": self._account_options[acc_label],
            "type": tx_type,
            "amount": amount,
        }
        cat_label = self.tx_category_menu.get()
        if cat_label in self._category_options:
            payload["category_id"] = self._category_options[cat_label]
        description = self.tx_desc_entry.get().strip()
        if description:
            payload["description"] = description

        def action() -> None:
            self.client.create_transaction(payload)
            self.tx_amount_entry.delete(0, tk.END)
            self.tx_desc_entry.delete(0, tk.END)
            self.refresh_accounts()
            self.refresh_transactions()

        self._guard(action, "Операция добавлена")

    def _on_close(self) -> None:
        if self._owns_client:
            self.client.close()
        self.destroy()


def run_ui() -> None:
    """Запустить десктопное окно (блокирующий вызов mainloop)."""
    ctk.set_appearance_mode("system")
    ctk.set_default_color_theme("blue")
    MainWindow().mainloop()
