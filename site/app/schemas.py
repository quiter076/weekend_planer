"""Pydantic-схемы: что API получает на вход и что отдаёт наружу.

Схемы отделяют «внутренние» ORM-модели от формата ответа. Например,
PlaceOut умеет читать данные прямо из объекта Place (from_attributes=True).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Допустимые значения длительности и транспорта.
Duration = Literal["2h", "3h", "day"]
Transport = Literal["walk", "car"]


class PlaceOut(BaseModel):
    """Место в ответе API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Номер места")
    name: str = Field(description="Название места")
    category: str = Field(description="Категория латиницей: restaurant, park, ...")
    category_label: str = Field(description="Категория по-русски")
    category_icon: str = Field(description="Значок категории")
    latitude: float = Field(description="Широта")
    longitude: float = Field(description="Долгота")
    avg_check_rub: int = Field(description="Средний чек, ₽")
    rating: float = Field(description="Рейтинг от 0 до 5")
    is_free: bool = Field(description="Бесплатное ли место")


class CategoryOut(BaseModel):
    """Категория мест с количеством мест в ней."""

    key: str
    label: str
    icon: str
    count: int


class RouteRequest(BaseModel):
    """Параметры запроса на построение маршрута."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "duration": "3h",
                    "budget": 2500,
                    "transport": "walk",
                    "categories": [],
                }
            ]
        }
    )

    duration: Duration = Field(
        default="2h", description="Длительность: 2h, 3h или day"
    )
    budget: int = Field(
        default=2500,
        ge=0,
        le=100000,
        description="Бюджет на средние чеки, ₽",
    )
    transport: Transport = Field(
        default="walk", description="walk — пешком, car — на машине"
    )
    categories: list[str] = Field(
        default_factory=list,
        description="Ключи категорий; пустой список — все категории",
    )


class RouteStopOut(BaseModel):
    """Остановка маршрута в ответе API."""

    place_id: int
    name: str
    category: str
    category_label: str
    category_icon: str
    arrival_time: str
    travel_minutes: int
    visit_minutes: int
    check_rub: int
    latitude: float
    longitude: float


class RouteResponse(BaseModel):
    """Готовый маршрут."""

    duration: str
    duration_label: str
    transport: str
    transport_label: str
    total_minutes: int
    total_cost: int
    travel_minutes: int
    start_point: str
    stops: list[RouteStopOut]
    note: str


class SaveRouteRequest(BaseModel):
    """Что приходит при сохранении маршрута через API."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "title": "Суббота в центре",
                    "duration": "3h",
                    "budget": 2500,
                    "transport": "walk",
                    "categories": [],
                }
            ]
        }
    )

    title: str = Field(
        min_length=1,
        max_length=150,
        description="Название маршрута",
        examples=["Суббота в центре"],
    )
    duration: Duration = Field(
        default="2h", description="Длительность: 2h, 3h или day"
    )
    budget: int = Field(
        default=2500,
        ge=0,
        le=100000,
        description="Бюджет на средние чеки, ₽",
    )
    transport: Transport = Field(
        default="walk", description="walk — пешком, car — на машине"
    )
    categories: list[str] = Field(
        default_factory=list,
        description="Ключи категорий; пустой список — все категории",
    )


class SavedStopOut(BaseModel):
    """Остановка сохранённого маршрута."""

    model_config = ConfigDict(from_attributes=True)

    position: int
    arrival_time: str
    travel_minutes: int
    visit_minutes: int
    place: PlaceOut


class SavedRouteOut(BaseModel):
    """Сохранённый маршрут целиком."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    duration: str
    duration_label: str
    transport: str
    transport_label: str
    budget: int
    total_minutes: int
    total_cost: int
    created_at: datetime
    stops: list[SavedStopOut]


class WeatherDayOut(BaseModel):
    """Прогноз на один день."""

    date: str
    weekday: str
    weather_code: int
    description: str
    icon: str
    temp_max: float
    temp_min: float
    precipitation_probability: int | None = None


class WeatherOut(BaseModel):
    """Текущая погода и прогноз на несколько дней."""

    temperature: float
    feels_like: float
    humidity: int
    wind_speed: float
    weather_code: int
    description: str
    icon: str
    days: list[WeatherDayOut]
    source: str = "Open-Meteo"
