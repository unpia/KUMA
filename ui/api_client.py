"""Тонкий HTTP-клиент UI к локальному backend (без открытия браузера)."""

from typing import Any

import httpx

from app.core.config import settings


class ApiError(Exception):
    """Ошибка обращения к backend (не-HTTP-успех)."""

    def __init__(self, status_code: int, message: str, payload: Any = None) -> None:
        self.status_code = status_code
        self.message = message
        self.payload = payload
        super().__init__(message)


def _extract_message(response: httpx.Response) -> str:
    """Достать человекочитаемое сообщение из единого формата ошибок."""
    try:
        data = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict) and error.get("message"):
        return str(error["message"])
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
        response = self._client.request(method, path, **kwargs)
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

    def create_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/accounts", json=payload)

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

    # --- Операции --------------------------------------------------------------

    def list_transactions(self, **filters: Any) -> list[dict[str, Any]]:
        params = {key: value for key, value in filters.items() if value is not None}
        return self._request("GET", f"{self._prefix}/transactions", params=params)

    def create_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/transactions", json=payload)

    # --- Переводы --------------------------------------------------------------

    def create_transfer(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"{self._prefix}/transfers", json=payload)
