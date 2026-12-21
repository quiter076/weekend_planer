"""Общий объект Jinja2Templates и глобальные подписи для шаблонов."""

from fastapi.templating import Jinja2Templates

from .config import (
    BASE_DIR,
    CATEGORY_ICONS,
    CATEGORY_LABELS,
    DURATION_LABELS,
    TRANSPORT_LABELS,
)

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))


def rub(value) -> str:
    """Фильтр Jinja: число с пробелами между разрядами (1500 -> 1 500)."""
    try:
        return f"{int(value):,}".replace(",", " ")
    except (TypeError, ValueError):
        return str(value)


# В шаблонах можно писать {{ place.avg_check_rub|rub }}.
templates.env.filters["rub"] = rub


def plural(value, one="остановка", few="остановки", many="остановок") -> str:
    """Фильтр Jinja: правильная форма слова после числа (2 остановки, 5 остановок)."""
    try:
        number = abs(int(value))
    except (TypeError, ValueError):
        return many
    if number % 10 == 1 and number % 100 != 11:
        return one
    if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14:
        return few
    return many


templates.env.filters["plural"] = plural

# В шаблонах можно писать {{ CATEGORY_LABELS[place.category] }}.
templates.env.globals.update(
    CATEGORY_LABELS=CATEGORY_LABELS,
    CATEGORY_ICONS=CATEGORY_ICONS,
    DURATION_LABELS=DURATION_LABELS,
    TRANSPORT_LABELS=TRANSPORT_LABELS,
)
