"""Общие настройки проекта.

Здесь собраны пути, адреса внешнего API и константы, которые
используются в нескольких модулях. Так их легко менять в одном месте.
"""

import os
from pathlib import Path

# Корень проекта site/ (файл лежит в site/app/config.py, поэтому поднимаемся на два уровня).
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Путь к базе можно переопределить переменной окружения UFA_DB_PATH.
# Это удобно для автотестов: они используют отдельный временный файл и
# не портят основную базу ufa.db.
_db_path_env = os.environ.get("UFA_DB_PATH")
DB_PATH = Path(_db_path_env).expanduser() if _db_path_env else BASE_DIR / "ufa.db"
if not DB_PATH.is_absolute():
    DB_PATH = (BASE_DIR / DB_PATH).resolve()

# Для SQLite в SQLAlchemy важно использовать прямые слэши в пути.
DB_URL = f"sqlite:///{DB_PATH.as_posix()}"

# Адрес, по которому лежит копия исходных данных о местах.
VENUES_CSV = DATA_DIR / "ufa_venues.csv"

# --- Внешнее API: Open-Meteo (погода) ---
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
UFA_LAT = 54.735
UFA_LON = 55.960
# Кэш в памяти: чтобы не дёргать API на каждое открытие главной страницы.
WEATHER_CACHE_SECONDS = 600  # 10 минут
WEATHER_ERROR_CACHE_SECONDS = 300  # 5 минут не повторять запрос после ошибки
WEATHER_STALE_SECONDS = 6 * 3600  # 6 часов можно показывать последний успешный ответ
WEATHER_TIMEOUT_SECONDS = 8

# --- Параметры маршрутов ---
# Скорости примерно как в ноутбуке-анализе: пешком и с учётом городского трафика.
SPEED_KMH = {"walk": 4.5, "car": 20.0}
TRANSPORT_LABELS = {"walk": "Пешком", "car": "На машине"}

# Сколько минут занимает визит в место разных категорий.
VISIT_MINUTES = {
    "restaurant": 60,
    "museum": 60,
    "park": 45,
    "spa": 90,
    "cinema": 100,
    "mall": 60,
    "landmark": 30,
    "sport": 60,
    "entertainment": 60,
}

# Варианты длительности: ключ из формы -> минуты, подпись и лимит остановок.
DURATIONS = {"2h": 120, "3h": 180, "day": 600}
DURATION_LABELS = {"2h": "2 часа", "3h": "3 часа", "day": "Весь день"}
MAX_STOPS = {"2h": 2, "3h": 3, "day": 6}
# Время старта для каждого сценария (часы, минуты).
START_TIMES = {"2h": (14, 0), "3h": (12, 0), "day": (11, 0)}

# Точка старта — центр Уфы, рядом с Арт-квадратом.
START_POINT = (54.735, 55.960)
START_POINT_LABEL = "Центр Уфы (у Арт-квадрата)"

# Подписи и значки категорий для шаблонов и API.
CATEGORY_LABELS = {
    "restaurant": "Ресторан",
    "museum": "Музей",
    "park": "Парк",
    "spa": "СПА",
    "cinema": "Кинотеатр",
    "mall": "Торговый центр",
    "landmark": "Достопримечательность",
    "sport": "Спорт",
    "entertainment": "Развлечения",
}

CATEGORY_ICONS = {
    "restaurant": "🍽️",
    "museum": "🏛️",
    "park": "🌳",
    "spa": "♨️",
    "cinema": "🎬",
    "mall": "🛍️",
    "landmark": "🗿",
    "sport": "🏃",
    "entertainment": "🎨",
}
