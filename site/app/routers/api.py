"""JSON API сервиса.

Все адреса начинаются с /api. Документация Swagger доступна на /docs.
API использует те же функции, что и HTML-страницы: crud, планировщик
маршрутов и клиент погоды.
"""

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from .. import crud
from ..config import CATEGORY_LABELS
from ..database import get_db
from ..schemas import (
    CategoryOut,
    PlaceOut,
    RouteRequest,
    RouteResponse,
    SaveRouteRequest,
    SavedRouteOut,
    WeatherOut,
)
from ..services.route_planner import build_route
from ..services.weather import get_weather

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


def _check_categories(categories: list[str]) -> None:
    """Не даёт передать в API неизвестные категории."""
    unknown = [category for category in categories if category not in CATEGORY_LABELS]
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Неизвестные категории: {', '.join(unknown)}",
        )


@router.get(
    "/places",
    response_model=list[PlaceOut],
    summary="Список мест",
    tags=["Места"],
    response_description="Список мест в формате JSON",
)
def api_places(
    category: str | None = Query(
        default=None, description="Ключ категории: restaurant, museum, park, ..."
    ),
    max_price: int | None = Query(
        default=None, ge=0, le=100000, description="Максимальный средний чек, ₽"
    ),
    min_rating: float | None = Query(
        default=None, ge=0, le=5, description="Минимальный рейтинг (0–5)"
    ),
    q: str | None = Query(default=None, description="Поиск по названию"),
    sort: Literal["rating", "cheap", "expensive", "name"] = Query(
        default="rating", description="Сортировка: rating, cheap, expensive, name"
    ),
    db: Session = Depends(get_db),
):
    """Возвращает места с фильтрами. Пустой результат — это не ошибка."""
    if category and category not in CATEGORY_LABELS:
        raise HTTPException(status_code=400, detail="Неизвестная категория")

    return crud.list_places(
        db,
        category=category,
        max_price=max_price,
        min_rating=min_rating,
        search=q,
        sort=sort,
    )


@router.get(
    "/categories",
    response_model=list[CategoryOut],
    summary="Категории",
    tags=["Места"],
)
def api_categories(db: Session = Depends(get_db)):
    """Список категорий с количеством мест в каждой."""
    return crud.get_categories(db)


@router.get(
    "/places/{place_id}",
    response_model=PlaceOut,
    summary="Одно место",
    tags=["Места"],
)
def api_place(place_id: int, db: Session = Depends(get_db)):
    place = crud.get_place(db, place_id)
    if place is None:
        raise HTTPException(status_code=404, detail="Место не найдено")
    return place


@router.post(
    "/route",
    response_model=RouteResponse,
    summary="Построить маршрут",
    tags=["Маршруты"],
    response_description="Готовый маршрут со списком остановок",
)
def api_build_route(payload: RouteRequest, db: Session = Depends(get_db)):
    """Собирает маршрут по параметрам и возвращает остановки."""
    _check_categories(payload.categories)

    result = build_route(
        crud.list_places(db),
        duration=payload.duration,
        budget=payload.budget,
        transport=payload.transport,
        categories=payload.categories,
    )
    return result


@router.post(
    "/routes",
    response_model=SavedRouteOut,
    status_code=201,
    summary="Сохранить маршрут",
    tags=["Маршруты"],
    response_description="Сохранённый маршрут с остановками",
)
def api_save_route(payload: SaveRouteRequest, db: Session = Depends(get_db)):
    """Пересобирает маршрут и сохраняет его вместе с остановками в БД."""
    _check_categories(payload.categories)

    params = RouteRequest(
        duration=payload.duration,
        budget=payload.budget,
        transport=payload.transport,
        categories=payload.categories,
    )
    result = build_route(
        crud.list_places(db),
        duration=params.duration,
        budget=params.budget,
        transport=params.transport,
        categories=params.categories,
    )
    if not result["stops"]:
        raise HTTPException(
            status_code=400,
            detail="Маршрут не собран: измените время, бюджет или категории",
        )

    return crud.save_route(
        db,
        title=payload.title,
        params=params,
        route=RouteResponse(**result),
    )


@router.get(
    "/routes",
    response_model=list[SavedRouteOut],
    summary="Сохранённые маршруты",
    tags=["Маршруты"],
)
def api_saved_routes(db: Session = Depends(get_db)):
    """Список сохранённых маршрутов, новые сверху."""
    return crud.list_saved_routes(db)


@router.get(
    "/routes/{route_id}",
    response_model=SavedRouteOut,
    summary="Один сохранённый маршрут",
    tags=["Маршруты"],
)
def api_saved_route(route_id: int, db: Session = Depends(get_db)):
    route = crud.get_saved_route(db, route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Маршрут не найден")
    return route


@router.delete(
    "/routes/{route_id}",
    status_code=204,
    summary="Удалить маршрут",
    tags=["Маршруты"],
)
def api_delete_route(route_id: int, db: Session = Depends(get_db)):
    """Удаляет маршрут. Остановки удаляются каскадно."""
    if not crud.delete_saved_route(db, route_id):
        raise HTTPException(status_code=404, detail="Маршрут не найден")
    return Response(status_code=204)


@router.get(
    "/weather",
    response_model=WeatherOut,
    summary="Погода в Уфе",
    tags=["Погода"],
)
def api_weather():
    """Текущая погода и прогноз на 3 дня (Open-Meteo)."""
    try:
        return get_weather()
    except Exception as error:  # noqa: BLE001
        logger.warning("Open-Meteo недоступен: %s", error)
        raise HTTPException(
            status_code=503,
            detail="Сервис погоды временно недоступен",
        )
