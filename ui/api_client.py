"""Тонкий HTTP-клиент UI к локальному backend (без открытия браузера).

Покрывает все эндпоинты `/api/v1`: счета, категории, операции, переводы,
бюджеты, регулярные шаблоны, аналитику и экспорт операций в CSV.
Все ошибки backend приводятся к единому исключению `ApiError`,
которое извлекает человекочитаемый текст из JSON-поля `error.message`.
"""

from typing import Any

import httpx

from app.core.config import settings


class ApiError(Exception):
    """Ошибка обращения к backend (не-HTTP-успех или сеть недоступна)."""

    def __init__(self, status_code: int, message: str, payload: Any = None) -> None:
        self.status_code = status_code
        self.message = message
        self.payload = payload
        super().__init__(message)


def _details_to_text(details: Any) -> str:
    """Собрать текст из списка деталей валидации (422) в читаемую строку."""
    if not isinstance(details, list):
        return ""
    parts: list[str] = []
    for item in details:
        if not isinstance(item, dict):
            continue
        message = item.get("message")
        if not message:
            continue
        field = item.get("field")
        parts.append(f"{field}: {message}" if field else str(message))
    return "; ".join(parts)


def _extract_message(response: httpx.Response) -> str:
    """Достать человекочитаемое сообщение из единого формата ошибок."""
    try:
        data = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        message = str(error.get("message") or f"HTTP {response.status_code}")
        details_text = _details_to_text(error.get("details"))
        return f"{message} ({details_text})" if details_text else message
    return f"HTTP {response.status_code}"


class ApiClient:
    """Обёртка над httpx для вызовов REST API приложения."""

    def __init__(self, base_url: str | None = None, timeout: float = 10.0) -> None:
        self.base_url = (base_url or settings.base_url).rstrip("/")
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)
        self._prefix = settings.api_v1_prefix

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            # Backend недоступен — отдаём понятное сообщение вместо стектрейса.
            raise ApiError(0, f"Backend недоступен: {exc}") from exc
        if response.status_code >= 400:
            raise ApiError(response.status_code, _extract_message(response))
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # --- Система ---------------------------------------------------------------

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    # --- Счета -----------------------------------------------------------------

    def list_accounts(self, only_active: bool = False) -> list[dict[str, Any]]:
        return self._request("GET", f"{self._prefix}/accounts", params={"only_active": only_active})

    def get_account(self, account_id: int) -> dict[str, Any]:
        return self._request("GET", f"{self._prefix}/accounts/{account_id}")

    def create_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/accounts", json=payload)

    def update_account(self, account_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PATCH", f"{self._prefix}/accounts/{account_id}", json=payload)

    def delete_account(self, account_id: int) -> None:
        self._request("DELETE", f"{self._prefix}/accounts/{account_id}")

    # --- Категории -------------------------------------------------------------

    def list_categories(
        self, category_type: str | None = None, only_active: bool = False
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"only_active": only_active}
        if category_type is not None:
            params["type"] = category_type
        return self._request("GET", f"{self._prefix}/categories", params=params)

    def create_category(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/categories", json=payload)

    def delete_category(self, category_id: int) -> None:
        self._request("DELETE", f"{self._prefix}/categories/{category_id}")

    # --- Операции --------------------------------------------------------------

    def list_transactions(self, **filters: Any) -> list[dict[str, Any]]:
        params = {key: value for key, value in filters.items() if value is not None}
        return self._request("GET", f"{self._prefix}/transactions", params=params)

    def create_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/transactions", json=payload)

    def delete_transaction(self, transaction_id: int) -> None:
        self._request("DELETE", f"{self._prefix}/transactions/{transaction_id}")

    def export_transactions_csv(self, **filters: Any) -> bytes:
        """Скачать CSV-экспорт операций (байты вместе с UTF-8 BOM)."""
        params = {key: value for key, value in filters.items() if value is not None}
        try:
            response = self._client.get(f"{self._prefix}/transactions/export", params=params)
        except httpx.HTTPError as exc:
            raise ApiError(0, f"Backend недоступен: {exc}") from exc
        if response.status_code >= 400:
            raise ApiError(response.status_code, _extract_message(response))
        return response.content

    # --- Переводы --------------------------------------------------------------

    def create_transfer(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/transfers", json=payload)

    # --- Бюджеты ---------------------------------------------------------------

    def list_budgets(
        self,
        month: str | None = None,
        year: int | None = None,
        category_id: int | None = None,
    ) -> list[dict[str, Any]]:
        # `month` — строка «YYYY-MM» (как ожидает эндпоинт), `year` — число.
        params: dict[str, Any] = {}
        if month is not None:
            params["month"] = month
        if year is not None:
            params["year"] = year
        if category_id is not None:
            params["category_id"] = category_id
        return self._request("GET", f"{self._prefix}/budgets", params=params)

    def create_budget(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/budgets", json=payload)

    def update_budget(self, budget_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PATCH", f"{self._prefix}/budgets/{budget_id}", json=payload)

    def delete_budget(self, budget_id: int) -> None:
        self._request("DELETE", f"{self._prefix}/budgets/{budget_id}")

    # --- Регулярные шаблоны -----------------------------------------------------

    def list_templates(
        self, only_active: bool = False, account_id: int | None = None
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"only_active": only_active}
        if account_id is not None:
            params["account_id"] = account_id
        return self._request("GET", f"{self._prefix}/templates", params=params)

    def create_template(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/templates", json=payload)

    def update_template(self, template_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PATCH", f"{self._prefix}/templates/{template_id}", json=payload)

    def delete_template(self, template_id: int) -> None:
        self._request("DELETE", f"{self._prefix}/templates/{template_id}")

    def apply_template(self, template_id: int) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/templates/{template_id}/apply")

    # --- Аналитика -------------------------------------------------------------

    def analytics_summary(
        self,
        date_from: str | None = None,
        date_to: str | None = None,
        month: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if month is not None:
            params["month"] = month
        else:
            if date_from is not None:
                params["date_from"] = date_from
            if date_to is not None:
                params["date_to"] = date_to
        return self._request("GET", f"{self._prefix}/analytics/summary", params=params)
