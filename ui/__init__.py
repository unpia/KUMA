"""Desktop UI на CustomTkinter (нативное окно Windows).

Точка входа: ui.app.run_ui. UI общается с backend через ui.api_client.ApiClient.
"""

from ui.app import MainWindow, run_ui

__all__ = ["MainWindow", "run_ui"]
