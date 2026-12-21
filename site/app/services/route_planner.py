"""Планировщик маршрута выходного дня.

Алгоритм намеренно простой — жадный:
1. Начинаем в центре Уфы.
2. Пока есть время и бюджет, выбираем следующее место.
3. Из всех подходящих мест берём то, у которого выше оценка:
   рейтинг минус небольшой штраф за дорогу плюс бонус за новую категорию.
4. Обязательно проверяем, что после визита успеем вернуться в центр.

Это не точный оптимум (полный перебор всех вариантов), зато код понятен
и быстро работает даже на большом числе мест.
"""

from math import asin, cos, radians, sin, sqrt

from ..config import (
    DURATIONS,
    DURATION_LABELS,
    MAX_STOPS,
    SPEED_KMH,
    START_POINT,
    START_POINT_LABEL,
    START_TIMES,
    TRANSPORT_LABELS,
    VISIT_MINUTES,
)
from ..models import Place


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Расстояние между двумя точками на земном шаре в километрах.

    Формула гаверсинуса. Для Уфы (расстояния в пределах 10 км) она даёт
    достаточно точный результат.
    """
    radius = 6371.0088  # средний радиус Земли, км

    p1, p2 = radians(lat1), radians(lat2)
    dp = p2 - p1
    dl = radians(lon2 - lon1)

    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * radius * asin(sqrt(a))


def travel_minutes(
    point_a: tuple[float, float],
    point_b: tuple[float, float],
    transport: str,
) -> float:
    """Сколько минут занимает дорога между двумя точками."""
    speed = SPEED_KMH.get(transport, SPEED_KMH["walk"])
    return haversine_km(point_a[0], point_a[1], point_b[0], point_b[1]) / speed * 60


def clock(hour: int, minute: int, plus_minutes: float) -> str:
    """Превращает «старт + минуты» в строку времени вида 14:20."""
    total = hour * 60 + minute + int(round(plus_minutes))
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def build_route(
    places: list[Place],
    duration: str = "2h",
    budget: int = 2500,
    transport: str = "walk",
    categories: list[str] | None = None,
) -> dict:
    """Собирает маршрут и возвращает словарь-ответ для API и шаблонов.

    places     — список мест из базы;
    duration   — "2h", "3h" или "day";
    budget     — сколько рублей готовы потратить на чеки;
    transport  — "walk" или "car";
    categories — какие категории интересны (пустой список = все).
    """
    # Защита от некорректных значений, если функция вызвана не из API.
    if duration not in DURATIONS:
        duration = "2h"
    if transport not in SPEED_KMH:
        transport = "walk"

    limit_minutes = DURATIONS[duration]
    max_stops = MAX_STOPS[duration]
    start_hour, start_minute = START_TIMES[duration]

    # Сначала отбираем места по категориям.
    if categories:
        allowed = [p for p in places if p.category in categories]
    else:
        allowed = list(places)

    # Сортируем по рейтингу: так при равной оценке алгоритм предсказуем.
    allowed.sort(key=lambda p: (-p.rating, p.id))

    selected: list[dict] = []
    selected_ids: set[int] = set()
    used_categories: set[str] = set()
    current_point = START_POINT
    elapsed = 0.0  # время с учётом дорог и визитов, без возврата
    travel_total = 0.0
    total_cost = 0

    while len(selected) < max_stops:
        best = None

        for place in allowed:
            if place.id in selected_ids:
                continue

            leg = travel_minutes(
                current_point, (place.latitude, place.longitude), transport
            )
            back = travel_minutes(
                (place.latitude, place.longitude), START_POINT, transport
            )
            visit = VISIT_MINUTES.get(place.category, 60)

            # Проверяем, что успеем доехать, погулять и вернуться.
            if elapsed + leg + visit + back > limit_minutes:
                continue
            # Проверяем бюджет.
            if total_cost + place.avg_check_rub > budget:
                continue

            # Оценка: рейтинг важнее всего, дорога немного штрафуется,
            # новая категория даёт бонус (маршрут получается разнообразнее).
            score = place.rating - 0.02 * leg
            if place.category not in used_categories:
                score += 0.3

            if best is None or score > best["score"]:
                best = {
                    "place": place,
                    "leg": leg,
                    "visit": visit,
                    "back": back,
                    "score": score,
                }

        if best is None:
            break

        place = best["place"]
        arrival = elapsed + best["leg"]
        elapsed = arrival + best["visit"]
        travel_total += best["leg"]
        total_cost += place.avg_check_rub
        selected_ids.add(place.id)
        used_categories.add(place.category)
        current_point = (place.latitude, place.longitude)

        selected.append(
            {
                "place_id": place.id,
                "name": place.name,
                "category": place.category,
                "category_label": place.category_label,
                "category_icon": place.category_icon,
                "arrival_time": clock(start_hour, start_minute, arrival),
                "travel_minutes": int(round(best["leg"])),
                "visit_minutes": best["visit"],
                "check_rub": place.avg_check_rub,
                "latitude": place.latitude,
                "longitude": place.longitude,
            }
        )

    # Возврат в центр после последней остановки.
    if selected:
        last = selected[-1]
        back_home = travel_minutes(
            (last["latitude"], last["longitude"]), START_POINT, transport
        )
        total_minutes = elapsed + back_home
        total_travel = travel_total + back_home
    else:
        total_minutes = 0.0
        total_travel = 0.0

    # Пояснение для пользователя, если маршрут не собрался или он короткий.
    if not selected:
        note = (
            "Не удалось собрать маршрут: попробуйте увеличить время, "
            "бюджет или выбрать другие категории."
        )
    elif duration == "2h" and len(selected) == 1:
        note = (
            "В двухчасовой слот помещается только одна остановка. "
            "Попробуйте сценарий на 3 часа."
        )
    else:
        note = (
            f"Маршрут собран жадным алгоритмом: остановок — {len(selected)}, "
            f"время в пути — {round(total_travel)} мин."
        )

    return {
        "duration": duration,
        "duration_label": DURATION_LABELS.get(duration, duration),
        "transport": transport,
        "transport_label": TRANSPORT_LABELS.get(transport, transport),
        "total_minutes": int(round(total_minutes)),
        "total_cost": total_cost,
        "travel_minutes": int(round(total_travel)),
        "start_point": START_POINT_LABEL,
        "stops": selected,
        "note": note,
    }
