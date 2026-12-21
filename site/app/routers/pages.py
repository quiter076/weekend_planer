"""HTML-страницы сайта.

Здесь только браузерные страницы: главная, каталог, карточка места,
конструктор маршрута, сохранённые маршруты и страница «О проекте».
JSON-API лежит в routers/api.py.
"""

import logging

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from .. import crud
from ..config import CATEGORY_LABELS, DURATIONS, DURATION_LABELS, TRANSPORT_LABELS
from ..database import get_db
from ..schemas import RouteRequest, RouteResponse
from ..services.route_planner import build_route
from ..services.weather import get_weather
from ..templating import templates

logger = logging.getLogger(__name__)

router = APIRouter(include_in_schema=False)


# ---------- Вспомогательные функции ----------

def _to_int(value: str | None, default: int | None = None) -> int | None:
    """Безопасно превращает строку в int (для GET-фильтров)."""
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _to_float(value: str | None, default: float | None = None) -> float | None:
    """Безопасно превращает строку в float."""
    try:
        return float(value.replace(",", ".")) if value not in (None, "") else default
    except (TypeError, ValueError, AttributeError):
        return default


def _clean_categories(categories: list[str]) -> list[str]:
    """Оставляет только известные категории и убирает пустые значения."""
    known = set(CATEGORY_LABELS)
    return [category for category in categories if category in known]


def _load_weather() -> tuple[dict | None, str | None]:
    """Пробует получить погоду; при ошибке возвращает текст для пользователя."""
    try:
        return get_weather(), None
    except Exception as error:  # noqa: BLE001 — сайт не должен падать из-за внешнего API
        logger.warning("Не удалось получить погоду: %s", error)
        return None, "Погода временно недоступна — внешний сервис не ответил."


# ---------- Главная ----------

@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    """Главная страница: погода, статистика, категории и пара мест."""
    places = crud.list_places(db)
    weather, weather_error = _load_weather()
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "request": request,
            "places_count": len(places),
            "categories": crud.get_categories(db),
            "stats": crud.get_stats(db),
            "featured": places[:3],
            "weather": weather,
            "weather_error": weather_error,
        },
    )


# ---------- Каталог мест ----------

@router.get("/places", response_class=HTMLResponse)
def places_page(
    request: Request,
    category: str | None = None,
    max_price: str | None = None,
    min_rating: str | None = None,
    q: str | None = None,
    sort: str = "rating",
    db: Session = Depends(get_db),
):
    """Каталог с фильтрами. Параметры берутся из строки запроса."""
    # Неизвестные значения не ломают страницу, а просто игнорируются.
    if category not in CATEGORY_LABELS:
        category = None
    if sort not in {"rating", "cheap", "expensive", "name"}:
        sort = "rating"

    max_price_value = _to_int(max_price)
    min_rating_value = _to_float(min_rating)
    search_value = (q or "").strip()

    places = crud.list_places(
        db,
        category=category,
        max_price=max_price_value,
        min_rating=min_rating_value,
        search=search_value or None,
        sort=sort,
    )

    return templates.TemplateResponse(
        request,
        "places.html",
        {
            "request": request,
            "places": places,
            "categories": crud.get_categories(db),
            "filters": {
                "category": category,
                "max_price": max_price_value,
                "min_rating": min_rating_value,
                "q": search_value,
                "sort": sort,
            },
            "has_filters": any(
                [category, max_price_value, min_rating_value, search_value]
            ),
        },
    )


@router.get("/places/{place_id}", response_class=HTMLResponse)
def place_detail(place_id: int, request: Request, db: Session = Depends(get_db)):
    """Карточка одного места."""
    place = crud.get_place(db, place_id)
    if place is None:
        raise HTTPException(status_code=404, detail="Место не найдено")
    return templates.TemplateResponse(
        request,
        "place_detail.html",
        {"request": request, "place": place},
    )


# ---------- Конструктор маршрута ----------

def _route_context(
    db: Session,
    result: dict | None = None,
    error: str | None = None,
    form_data: dict | None = None,
) -> dict:
    """Общие данные для страницы конструктора."""
    return {
        "result": result,
        "error": error,
        "categories": crud.get_categories(db),
        "durations": DURATION_LABELS,
        "transports": TRANSPORT_LABELS,
        "form_data": form_data or {
            "duration": "2h",
            "budget": 2500,
            "transport": "walk",
            "categories": [],
        },
    }


@router.get("/route", response_class=HTMLResponse)
def route_page(request: Request, db: Session = Depends(get_db)):
    """Форма конструктора маршрута."""
    error = None
    if request.query_params.get("error") == "empty":
        error = "Не получилось собрать маршрут для сохранения: измените параметры."

    return templates.TemplateResponse(
        request,
        "route_builder.html",
        {"request": request, **_route_context(db, error=error)},
    )


@router.post("/route", response_class=HTMLResponse)
def route_build(
    request: Request,
    duration: str = Form("2h"),
    budget: str = Form("2500"),
    transport: str = Form("walk"),
    categories: list[str] = Form(default=[]),
    db: Session = Depends(get_db),
):
    """Строит маршрут по данным формы и показывает результат на той же странице."""
    if duration not in DURATIONS:
        duration = "2h"
    if transport not in TRANSPORT_LABELS:
        transport = "walk"

    budget_value = _to_int(budget, 2500) or 0
    budget_value = max(0, min(budget_value, 100000))
    chosen = _clean_categories(categories)

    result = build_route(
        crud.list_places(db),
        duration=duration,
        budget=budget_value,
        transport=transport,
        categories=chosen,
    )
    form_data = {
        "duration": duration,
        "budget": budget_value,
        "transport": transport,
        "categories": chosen,
    }
    return templates.TemplateResponse(
        request,
        "route_builder.html",
        {"request": request, **_route_context(db, result=result, form_data=form_data)},
    )


@router.post("/route/save")
def save_route_page(
    title: str = Form("Мой маршрут"),
    duration: str = Form("2h"),
    budget: str = Form("2500"),
    transport: str = Form("walk"),
    categories: list[str] = Form(default=[]),
    db: Session = Depends(get_db),
):
    """Пересобирает маршрут на сервере и сохраняет его в БД."""
    if duration not in DURATIONS:
        duration = "2h"
    if transport not in TRANSPORT_LABELS:
        transport = "walk"

    budget_value = _to_int(budget, 2500) or 0
    budget_value = max(0, min(budget_value, 100000))
    chosen = _clean_categories(categories)

    params = RouteRequest(
        duration=duration,
        budget=budget_value,
        transport=transport,
        categories=chosen,
    )
    result = build_route(
        crud.list_places(db),
        duration=params.duration,
        budget=params.budget,
        transport=params.transport,
        categories=params.categories,
    )
    if not result["stops"]:
        return RedirectResponse("/route?error=empty", status_code=303)

    saved = crud.save_route(
        db,
        title=title.strip() or "Мой маршрут",
        params=params,
        route=RouteResponse(**result),
    )
    return RedirectResponse(f"/saved/{saved.id}?saved=1", status_code=303)


# ---------- Сохранённые маршруты ----------

@router.get("/saved", response_class=HTMLResponse)
def saved_page(request: Request, db: Session = Depends(get_db)):
    """Список сохранённых маршрутов."""
    return templates.TemplateResponse(
        request,
        "saved_routes.html",
        {"request": request, "routes": crud.list_saved_routes(db)},
    )


@router.get("/saved/{route_id}", response_class=HTMLResponse)
def saved_detail(
    route_id: int,
    request: Request,
    saved: str | None = None,
    db: Session = Depends(get_db),
):
    """Подробная страница сохранённого маршрута."""
    route = crud.get_saved_route(db, route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="Маршрут не найден")
    return templates.TemplateResponse(
        request,
        "saved_route_detail.html",
        {"request": request, "route": route, "just_saved": saved == "1"},
    )


@router.post("/saved/{route_id}/delete")
def delete_saved_page(route_id: int, db: Session = Depends(get_db)):
    """Удаляет маршрут и возвращает в список."""
    crud.delete_saved_route(db, route_id)
    return RedirectResponse("/saved", status_code=303)


# ---------- О проекте ----------

@router.get("/about", response_class=HTMLResponse)
def about_page(request: Request):
    """Страница с описанием проекта и технологий."""
    return templates.TemplateResponse(
        request,
        "about.html",
        {"request": request},
    )
