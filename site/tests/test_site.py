"""Автотесты сайта.

Запуск из папки site/:
    pytest -q
"""

import pytest

from app import crud
from app.config import DURATIONS, MAX_STOPS
from app.database import SessionLocal
from app.routers import api as api_router
from app.services.route_planner import build_route


# ---------- Страницы ----------

def test_pages_open(client):
    """Основные HTML-страницы должны отвечать кодом 200."""
    urls = ["/", "/places", "/places/1", "/route", "/saved", "/about", "/docs"]
    for url in urls:
        response = client.get(url)
        assert response.status_code == 200, url


def test_page_404(client):
    """Несуществующая страница отдаёт HTML с кодом 404."""
    response = client.get("/places/99999")
    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]


def test_bad_filters_do_not_crash(client):
    """Некорректные GET-параметры не должны ронять каталог."""
    response = client.get("/places?category=unknown&max_price=abc&min_rating=zzz")
    assert response.status_code == 200


# ---------- API каталога ----------

def test_places_count(client):
    """После расширения справочника в базе 48 мест."""
    response = client.get("/api/places")
    assert response.status_code == 200
    places = response.json()
    assert len(places) == 48
    assert {"id", "name", "category", "avg_check_rub", "rating"} <= set(places[0])


def test_places_filters(client):
    """Фильтры category, max_price и min_rating работают через API."""
    museums = client.get("/api/places", params={"category": "museum"}).json()
    assert museums
    assert all(place["category"] == "museum" for place in museums)

    cheap = client.get("/api/places", params={"max_price": 500}).json()
    assert cheap
    assert all(place["avg_check_rub"] <= 500 for place in cheap)

    high = client.get("/api/places", params={"min_rating": 4.7}).json()
    assert high
    assert all(place["rating"] >= 4.7 for place in high)


def test_places_search_and_sort(client):
    """Поиск по названию и сортировка по цене."""
    found = client.get("/api/places", params={"q": "музей"}).json()
    assert found
    assert all("музей" in place["name"].lower() for place in found)

    cheap = client.get("/api/places", params={"sort": "cheap"}).json()
    prices = [place["avg_check_rub"] for place in cheap]
    assert prices == sorted(prices)

    expensive = client.get("/api/places", params={"sort": "expensive"}).json()
    prices = [place["avg_check_rub"] for place in expensive]
    assert prices == sorted(prices, reverse=True)


def test_place_detail_api(client):
    """Одно место и 404 для несуществующего."""
    response = client.get("/api/places/1")
    assert response.status_code == 200
    assert response.json()["name"] == "Душа Уфы"

    response = client.get("/api/places/99999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Место не найдено"


# ---------- Построение маршрута ----------

@pytest.mark.parametrize(
    "duration,budget,transport,max_stops",
    [
        ("2h", 2500, "walk", 2),
        ("3h", 2500, "walk", 3),
        ("day", 8500, "car", 6),
    ],
)
def test_route_constraints(client, duration, budget, transport, max_stops):
    """Маршрут соблюдает лимит времени, бюджета и число остановок."""
    response = client.post(
        "/api/route",
        json={
            "duration": duration,
            "budget": budget,
            "transport": transport,
            "categories": [],
        },
    )
    assert response.status_code == 200
    route = response.json()
    assert route["total_minutes"] <= DURATIONS[duration]
    assert route["total_cost"] <= budget
    assert len(route["stops"]) <= max_stops
    ids = [stop["place_id"] for stop in route["stops"]]
    assert len(ids) == len(set(ids))


def test_route_category_filter(client):
    """Если выбрать музеи, в маршрут попадут только музеи."""
    response = client.post(
        "/api/route",
        json={
            "duration": "day",
            "budget": 5000,
            "transport": "car",
            "categories": ["museum"],
        },
    )
    assert response.status_code == 200
    stops = response.json()["stops"]
    assert stops
    assert all(stop["category"] == "museum" for stop in stops)


def test_route_validation(client):
    """API отклоняет неверные параметры."""
    assert client.post("/api/route", json={"duration": "1h"}).status_code == 422
    assert client.post("/api/route", json={"budget": -1}).status_code == 422
    assert (
        client.post("/api/route", json={"categories": ["unknown"]}).status_code
        == 400
    )


# ---------- Сохранение и удаление ----------

def test_save_and_delete_route(client):
    """Сохранённый маршрут можно получить, затем удалить."""
    response = client.post(
        "/api/routes",
        json={
            "title": "Тестовый маршрут",
            "duration": "3h",
            "budget": 2500,
            "transport": "walk",
        },
    )
    assert response.status_code == 201
    route_id = response.json()["id"]
    assert response.json()["stops"]

    assert client.get(f"/api/routes/{route_id}").status_code == 200
    assert client.delete(f"/api/routes/{route_id}").status_code == 204
    assert client.get(f"/api/routes/{route_id}").status_code == 404


def test_save_via_form(client):
    """Сохранение маршрута через HTML-форму (редирект 303)."""
    response = client.post(
        "/route/save",
        data={"title": "Маршрут из формы", "duration": "3h", "budget": "2500", "transport": "walk"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location.startswith("/saved/")

    route_id = int(location.split("/")[2].split("?")[0])
    assert client.get(f"/api/routes/{route_id}").status_code == 200
    assert client.delete(f"/api/routes/{route_id}").status_code == 204


# ---------- Погода и ошибки внешнего API ----------

def test_weather_ok(client):
    """Погода отдаётся (в тестах — замоканные данные)."""
    response = client.get("/api/weather")
    assert response.status_code == 200
    assert response.json()["source"] == "Open-Meteo"


def test_weather_unavailable(client, monkeypatch):
    """Если внешнее API упало, сайт отвечает 503, а не падает."""
    def broken_weather():
        raise RuntimeError("Open-Meteo недоступен")

    monkeypatch.setattr(api_router, "get_weather", broken_weather)
    response = client.get("/api/weather")
    assert response.status_code == 503
    assert response.json()["detail"] == "Сервис погоды временно недоступен"


# ---------- Юнит-тесты планировщика ----------

def test_planner_directly():
    """Проверяем build_route напрямую, без HTTP."""
    with SessionLocal() as db:
        places = crud.list_places(db)

    route = build_route(places, duration="day", budget=8500, transport="car")
    assert route["total_minutes"] <= 600
    assert route["total_cost"] <= 8500
    assert len(route["stops"]) <= MAX_STOPS["day"]

    parks = build_route(
        places, duration="day", budget=0, transport="walk", categories=["park"]
    )
    assert parks["stops"]
    assert all(stop["category"] == "park" for stop in parks["stops"])
    assert parks["total_cost"] == 0


def test_planner_no_money_for_spa():
    """Если денег нет, платное СПА не попадёт в маршрут."""
    with SessionLocal() as db:
        places = crud.list_places(db)

    route = build_route(
        places, duration="day", budget=0, transport="walk", categories=["spa"]
    )
    assert route["stops"] == []
    assert "Не удалось собрать маршрут" in route["note"]
