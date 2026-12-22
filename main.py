"""Точка входа приложения.

Порядок запуска:
1. Uvicorn поднимается в фоновом daemon-потоке на 127.0.0.1:8000.
2. Ожидаем успешный healthcheck (`GET /health`).
3. Запускаем нативное окно CustomTkinter.

Флаг `--api-only` запускает только backend (без UI) — удобно для отладки Swagger.
"""

import argparse
import os
import sys
import threading
import time

import httpx
import uvicorn

from app.core.config import settings
from app.main import app

__all__ = ["app", "main"]

HEALTH_TIMEOUT_SECONDS = 20.0
HEALTH_POLL_INTERVAL_SECONDS = 0.25


def _ensure_std_streams() -> None:
    """Подстраховать вывод в windowed-сборке (.exe без консоли).

    В режиме ``--windowed`` у процесса нет консоли, поэтому ``sys.stdout`` и
    ``sys.stderr`` равны ``None``. Uvicorn и модуль ``logging`` пишут в ``stderr``,
    из-за чего приложение падало бы при первом запросе. Подменяем отсутствующие
    потоки на «пустой» (``os.devnull``), чтобы логирование не ломало работу.
    """
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


def _run_server() -> None:
    """Запустить Uvicorn (выполняется в отдельном потоке)."""
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level,
    )


def _wait_for_health(timeout: float = HEALTH_TIMEOUT_SECONDS) -> bool:
    """Дождаться, пока backend ответит на /health."""
    url = f"{settings.base_url}/health"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=1.0)
            if response.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(HEALTH_POLL_INTERVAL_SECONDS)
    return False


def _start_backend() -> threading.Thread:
    """Поднять backend в daemon-потоке и вернуть поток."""
    thread = threading.Thread(target=_run_server, name="uvicorn-backend", daemon=True)
    thread.start()
    return thread


def _keep_alive() -> None:
    """Режим API-only: удерживать процесс, пока пользователь не завершит его."""
    print("Backend запущен в режиме API-only. Для выхода нажмите Ctrl+C.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nЗавершение работы.")


def _launch_ui() -> bool:
    """Попытаться запустить desktop UI. Вернуть True, если UI запущен."""
    try:
        from ui.app import run_ui
    except ImportError:
        return False
    run_ui()
    return True


def main() -> int:
    _ensure_std_streams()
    parser = argparse.ArgumentParser(description="Платформа учёта расходов и бюджетов.")
    parser.add_argument(
        "--api-only",
        action="store_true",
        help="Запустить только backend без окна CustomTkinter.",
    )
    args = parser.parse_args()

    _start_backend()

    if not _wait_for_health():
        print(
            f"Не удалось дождаться ответа backend по адресу {settings.base_url}/health.\n"
            "Проверьте, не занят ли порт и корректность настроек в .env.",
            file=sys.stderr,
        )
        return 1

    print(f"Backend доступен: {settings.base_url}")
    print(f"Swagger UI: {settings.base_url}/docs")

    if args.api_only:
        _keep_alive()
        return 0

    if not _launch_ui():
        print("UI (ui/app.py) ещё не реализован — backend работает в режиме API-only.")
        _keep_alive()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
