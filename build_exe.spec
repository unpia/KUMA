# -*- mode: python ; coding: utf-8 -*-
"""Спецификация PyInstaller: сборка одного автономного файла KUMA.exe.

Особенности сборки:
* ``--onefile`` (``EXE`` с ``a.binaries``/``a.datas``) — единый .exe;
* ``--windowed`` (``console=False``) — без консольного окна;
* браузер не открывается — интерфейс рисует CustomTkinter, backend Uvicorn
  работает в фоновом потоке внутри того же процесса.

Внутрь .exe НЕ попадают файлы данных проекта (``*.db``, ``.env``), временные
файлы и каталоги ``build/``/``dist/``: в ``datas`` добавлены только ресурсы
CustomTkinter (темы/шрифты). База данных создаётся рядом с .exe во время работы
(см. ``app/core/config.py`` → ``app_base_dir``).

Сборка:
    pyinstaller build_exe.spec
или
    powershell -ExecutionPolicy Bypass -File build.ps1
"""

from PyInstaller.utils.hooks import collect_data_files

# --- Ресурсы CustomTkinter (JSON-темы, шрифты, иконки) ---------------------------
datas = collect_data_files("customtkinter")

# --- Скрытые импорты -----------------------------------------------------------
# Uvicorn динамически подгружает реализации loop/protocol/lifespan, поэтому
# статический анализатор их не видит — перечисляем явно.
hiddenimports = [
    "customtkinter",
    # UI-слой (окно импортируется внутри функции — подстраховываемся).
    "ui",
    "ui.app",
    "ui.api_client",
    # Пакеты приложения.
    "app",
    "app.main",
    "app.core.config",
    "app.core.database",
    "app.core.exceptions",
    "app.routers",
    "app.services",
    "app.repositories",
    "app.models",
    "app.schemas",
    # Uvicorn (динамические импорты).
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.http.httptools_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.protocols.websockets.wsproto_impl",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    # Транспорт и совместимость.
    "h11",
    "httptools",
    "websockets",
    "watchfiles",
    "httpx",
    "dotenv",
]

# Стандартные модули, которые не нужны в рантайме и лишь увеличивают размер.
excludes = [
    "pytest",
    "unittest",
    "test",
    "tkinter.test",
    "numpy",
    "scipy",
    "matplotlib",
    "pandas",
    "setuptools",
    "pip",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="KUMA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # --windowed: без консоли
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
