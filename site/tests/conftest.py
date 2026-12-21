"""Общие настройки для тестов.

Тесты используют отдельную временную базу: переменная UFA_DB_PATH
переопределяет путь к SQLite, поэтому основная ufa.db не меняется.
Погода замокана, чтобы тесты не зависели от интернета.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Чтобы из tests/ был виден пакет app/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Отдельная база для тестов. Настраиваем ДО импорта приложения.
TEST_DB = Path(tempfile.gettempdir()) / f"ufa_test_{os.getpid()}.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["UFA_DB_PATH"] = str(TEST_DB)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.database import engine  # noqa: E402
from app.routers import api as api_router  # noqa: E402
from app.routers import pages as pages_router  # noqa: E402

FAKE_WEATHER = {
    "temperature": -5.0,
    "feels_like": -8.0,
    "humidity": 80,
    "wind_speed": 3.0,
    "weather_code": 0,
    "description": "Ясно",
    "icon": "☀️",
    "days": [
        {
            "date": "2026-01-01",
            "weekday": "Чт",
            "weather_code": 0,
            "description": "Ясно",
            "icon": "☀️",
            "temp_max": -3.0,
            "temp_min": -9.0,
            "precipitation_probability": 0,
        }
    ],
    "source": "Open-Meteo",
}


@pytest.fixture(scope="session")
def client():
    """Один TestClient на все тесты; при входе срабатывает lifespan и seed."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def fake_weather(monkeypatch):
    """Подменяет обращение к Open-Meteo, чтобы тесты не ходили в интернет."""
    monkeypatch.setattr(pages_router, "get_weather", lambda: FAKE_WEATHER)
    monkeypatch.setattr(api_router, "get_weather", lambda: FAKE_WEATHER)


def pytest_sessionfinish(session, exitstatus):
    """Удаляет временную базу после тестов."""
    engine.dispose()  # закрываем соединения SQLAlchemy, иначе файл занят
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = Path(str(TEST_DB) + suffix)
        if path.exists():
            try:
                path.unlink()
            except PermissionError:
                # На Windows файл может освободиться чуть позже — это не ошибка теста.
                pass
