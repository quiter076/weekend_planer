"""Точка входа FastAPI-приложения.

Запуск: python run.py (или uvicorn app.main:app --reload).
При старте создаются таблицы БД и, если база пустая, загружаются места.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR
from .routers import api, pages
from .seed import init_db
from .templating import templates

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Код, который выполняется при запуске и остановке сервера."""
    init_db()  # создать таблицы и загрузить CSV, если база пустая
    yield


API_DESCRIPTION = """
Учебный API для подбора мест и маршрутов выходного дня в Уфе.
Данные — 48 мест из `ufa_venues.csv`, погода — Open-Meteo.

### Как пользоваться документацией
1. Раскройте нужный эндпоинт.
2. Нажмите **Try it out**.
3. Заполните параметры или JSON.
4. Нажмите **Execute** — ниже появится ответ.

### Разделы
- **Места** — каталог с фильтрами, поиском и карточкой места.
- **Маршруты** — построение, сохранение и удаление маршрутов.
- **Погода** — текущая погода и прогноз на 3 дня.

HTML-страницы сайта в документацию не включены — они открываются
в браузере (`/`, `/places`, `/route`, `/saved`).
"""

app = FastAPI(
    title="Планировщик выходных в Уфе — API",
    description=API_DESCRIPTION,
    version="1.0.0",
    lifespan=lifespan,
    openapi_tags=[
        {
            "name": "Места",
            "description": "Каталог мест Уфы: список, фильтры, поиск и карточка места.",
        },
        {
            "name": "Маршруты",
            "description": "Построение маршрута и работа с сохранёнными маршрутами.",
        },
        {
            "name": "Погода",
            "description": "Текущая погода и прогноз на 3 дня через Open-Meteo.",
        },
    ],
)

# Статика: Bootstrap, свой CSS и JS.
app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "app" / "static")),
    name="static",
)

# HTML-страницы и JSON API.
app.include_router(pages.router)
app.include_router(api.router)


@app.get("/healthz", include_in_schema=False)
def healthz():
    """Лёгкая проверка для хостинга: не обращается к погоде и внешним API."""
    return {"status": "ok"}


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Для /api отдаём JSON, для остальных адресов — красивую 404-страницу."""
    if request.url.path.startswith("/api/"):
        detail = getattr(exc, "detail", "Не найдено")
        return JSONResponse(status_code=404, content={"detail": detail})

    return templates.TemplateResponse(
        request,
        "404.html",
        {"request": request, "path": request.url.path},
        status_code=404,
    )
