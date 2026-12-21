"""Клиент внешнего API Open-Meteo (погода в Уфе).

Open-Meteo выбран потому, что не требует API-ключа и отдаёт готовый JSON.
Код погоды (weather_code) переводим в понятное описание и значок.

Ответ кэшируется в памяти на 10 минут, чтобы не отправлять запрос
на каждое открытие главной страницы.
"""

import time
from datetime import date

import requests

from ..config import (
    UFA_LAT,
    UFA_LON,
    WEATHER_CACHE_SECONDS,
    WEATHER_TIMEOUT_SECONDS,
    WEATHER_URL,
)

# Расшифровка кодов погоды WMO: код -> (описание, значок).
WEATHER_CODES = {
    0: ("Ясно", "☀️"),
    1: ("Преимущественно ясно", "🌤️"),
    2: ("Переменная облачность", "⛅"),
    3: ("Пасмурно", "☁️"),
    45: ("Туман", "🌫️"),
    48: ("Туман с изморозью", "🌫️"),
    51: ("Слабая морось", "🌦️"),
    53: ("Морось", "🌦️"),
    55: ("Сильная морось", "🌦️"),
    56: ("Ледяная морось", "🌧️"),
    57: ("Сильная ледяная морось", "🌧️"),
    61: ("Небольшой дождь", "🌧️"),
    63: ("Дождь", "🌧️"),
    65: ("Сильный дождь", "🌧️"),
    66: ("Ледяной дождь", "🌧️"),
    67: ("Сильный ледяной дождь", "🌧️"),
    71: ("Небольшой снег", "❄️"),
    73: ("Снег", "❄️"),
    75: ("Сильный снег", "❄️"),
    77: ("Снежные зёрна", "❄️"),
    80: ("Небольшой ливень", "🌦️"),
    81: ("Ливень", "🌧️"),
    82: ("Сильный ливень", "⛈️"),
    85: ("Небольшой снегопад", "❄️"),
    86: ("Сильный снегопад", "❄️"),
    95: ("Гроза", "⛈️"),
    96: ("Гроза с мелким градом", "⛈️"),
    99: ("Гроза с сильным градом", "⛈️"),
}

WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

# Кэш: словарь с последними данными и временем их получения.
_cache: dict = {"data": None, "timestamp": 0.0}


def describe_weather(code: int) -> tuple[str, str]:
    """Возвращает описание и значок для кода погоды WMO."""
    return WEATHER_CODES.get(code, ("Погода без описания", "🌡️"))


def _weekday(date_string: str) -> str:
    """Превращает '2026-12-20' в 'Вс'."""
    return WEEKDAYS[date.fromisoformat(date_string).weekday()]


def get_weather() -> dict:
    """Запрашивает погоду в Уфе и прогноз на 3 дня.

    Если данные есть в кэше и они свежие, возвращает их без запроса.
    При ошибке сети выбрасывает исключение — роутеры сами решают,
    что показать пользователю.
    """
    now = time.time()
    if _cache["data"] is not None and now - _cache["timestamp"] < WEATHER_CACHE_SECONDS:
        return _cache["data"]

    params = {
        "latitude": UFA_LAT,
        "longitude": UFA_LON,
        "timezone": "Asia/Yekaterinburg",
        "current": (
            "temperature_2m,relative_humidity_2m,"
            "apparent_temperature,weather_code,wind_speed_10m"
        ),
        "daily": (
            "weather_code,temperature_2m_max,"
            "temperature_2m_min,precipitation_probability_max"
        ),
        "forecast_days": 3,
    }

    response = requests.get(
        WEATHER_URL, params=params, timeout=WEATHER_TIMEOUT_SECONDS
    )
    response.raise_for_status()
    payload = response.json()

    current = payload["current"]
    daily = payload["daily"]

    days = []
    for index, day in enumerate(daily["time"]):
        code = int(daily["weather_code"][index])
        description, icon = describe_weather(code)
        days.append(
            {
                "date": day,
                "weekday": _weekday(day),
                "weather_code": code,
                "description": description,
                "icon": icon,
                "temp_max": float(daily["temperature_2m_max"][index]),
                "temp_min": float(daily["temperature_2m_min"][index]),
                "precipitation_probability": daily["precipitation_probability_max"][index],
            }
        )

    current_code = int(current["weather_code"])
    description, icon = describe_weather(current_code)

    data = {
        "temperature": float(current["temperature_2m"]),
        "feels_like": float(current["apparent_temperature"]),
        "humidity": int(current["relative_humidity_2m"]),
        "wind_speed": float(current["wind_speed_10m"]),
        "weather_code": current_code,
        "description": description,
        "icon": icon,
        "days": days,
        "source": "Open-Meteo",
    }

    _cache["data"] = data
    _cache["timestamp"] = now
    return data
