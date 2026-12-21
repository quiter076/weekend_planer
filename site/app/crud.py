"""Функции работы с базой данных (CRUD).

CRUD = Create, Read, Update, Delete. Здесь собраны запросы к таблицам,
чтобы роутеры не писали SQL/ORM-код напрямую.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import CATEGORY_ICONS, CATEGORY_LABELS
from .models import Place, RouteStop, SavedRoute
from .schemas import RouteRequest, RouteResponse


def list_places(
    db: Session,
    category: str | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    search: str | None = None,
    sort: str = "rating",
) -> list[Place]:
    """Возвращает места с необязательными фильтрами и сортировкой."""
    stmt = select(Place)

    if category:
        stmt = stmt.where(Place.category == category)
    if max_price is not None:
        stmt = stmt.where(Place.avg_check_rub <= max_price)
    if min_rating is not None:
        stmt = stmt.where(Place.rating >= min_rating)

    # Сортировка: по рейтингу (по умолчанию), по цене или по названию.
    if sort == "cheap":
        stmt = stmt.order_by(Place.avg_check_rub.asc(), Place.rating.desc())
    elif sort == "expensive":
        stmt = stmt.order_by(Place.avg_check_rub.desc(), Place.rating.desc())
    elif sort == "name":
        stmt = stmt.order_by(Place.name.asc())
    else:
        stmt = stmt.order_by(Place.rating.desc(), Place.avg_check_rub.asc())

    places = list(db.scalars(stmt).all())

    # Поиск по названию делаем в Python: SQLite не умеет регистронезависимый
    # LIKE для кириллицы, а мест в базе немного.
    if search:
        needle = search.strip().lower()
        places = [p for p in places if needle in p.name.lower()]

    return places


def get_place(db: Session, place_id: int) -> Place | None:
    """Одно место по id или None, если такого нет."""
    return db.get(Place, place_id)


def get_categories(db: Session) -> list[dict]:
    """Категории мест вместе с количеством мест в каждой."""
    rows = db.execute(
        select(Place.category, func.count(Place.id)).group_by(Place.category)
    ).all()

    categories = [
        {
            "key": key,
            "label": CATEGORY_LABELS.get(key, key),
            "icon": CATEGORY_ICONS.get(key, "📍"),
            "count": count,
        }
        for key, count in rows
        if key in CATEGORY_LABELS
    ]
    # Сначала показываем категории, где больше мест.
    categories.sort(key=lambda item: item["count"], reverse=True)
    return categories


def get_stats(db: Session) -> dict:
    """Небольшая сводка для главной страницы."""
    count = db.scalar(select(func.count(Place.id))) or 0
    avg_rating = db.scalar(select(func.avg(Place.rating))) or 0.0
    avg_check = db.scalar(select(func.avg(Place.avg_check_rub))) or 0.0
    free_count = db.scalar(
        select(func.count(Place.id)).where(Place.avg_check_rub == 0)
    ) or 0
    return {
        "places_count": count,
        "avg_rating": round(float(avg_rating), 2),
        "avg_check": int(round(float(avg_check))),
        "free_count": free_count,
    }


def save_route(
    db: Session,
    title: str,
    params: RouteRequest,
    route: RouteResponse,
) -> SavedRoute:
    """Сохраняет построенный маршрут и его остановки в БД.

    Маршрут пересобирается на сервере, а не принимается «как есть» от браузера:
    так в базу не попадут подделанные данные.
    """
    saved = SavedRoute(
        title=title.strip()[:150],
        duration=params.duration,
        transport=params.transport,
        budget=params.budget,
        total_minutes=route.total_minutes,
        total_cost=route.total_cost,
    )
    db.add(saved)
    db.flush()  # flush нужен, чтобы у saved появился id до добавления остановок

    for index, stop in enumerate(route.stops, start=1):
        saved.stops.append(
            RouteStop(
                place_id=stop.place_id,
                position=index,
                arrival_time=stop.arrival_time,
                travel_minutes=stop.travel_minutes,
                visit_minutes=stop.visit_minutes,
            )
        )

    db.commit()
    db.refresh(saved)  # подгружаем id, created_at и остановки
    return saved


def list_saved_routes(db: Session) -> list[SavedRoute]:
    """Все сохранённые маршруты, сначала новые."""
    stmt = select(SavedRoute).order_by(SavedRoute.created_at.desc())
    return list(db.scalars(stmt).all())


def get_saved_route(db: Session, route_id: int) -> SavedRoute | None:
    """Один сохранённый маршрут по id."""
    return db.get(SavedRoute, route_id)


def delete_saved_route(db: Session, route_id: int) -> bool:
    """Удаляет маршрут. Возвращает True, если он существовал."""
    route = db.get(SavedRoute, route_id)
    if route is None:
        return False
    db.delete(route)
    db.commit()
    return True
