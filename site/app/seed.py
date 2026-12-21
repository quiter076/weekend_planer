"""Создание таблиц и загрузка мест из CSV.

При запуске сайта init_db() создаёт таблицы и добавляет в places места
из data/ufa_venues.csv, которых ещё нет в базе. Если CSV дополнить новыми
строками, они подхватятся при следующем запуске, а старые места и
сохранённые маршруты не пострадают.
"""

import csv

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import VENUES_CSV
from .database import Base, SessionLocal, engine
from .models import Place


def seed_places(db: Session) -> int:
    """Добавляет в базу места из CSV, которых там ещё нет.

    Так можно дополнять справочник: новые строки в CSV подхватятся
    при следующем запуске, а старые записи и сохранённые маршруты
    останутся на месте. Возвращает количество добавленных строк.
    """
    if not VENUES_CSV.exists():
        existing = db.scalar(select(func.count(Place.id))) or 0
        if existing:
            return 0
        raise FileNotFoundError(f"Не найден файл с данными: {VENUES_CSV}")

    # Уже загруженные id и названия, чтобы не создавать дубликаты.
    existing_ids = set(db.scalars(select(Place.id)).all())
    existing_names = set(db.scalars(select(Place.name)).all())

    added = 0
    # utf-8-sig нужен, потому что CSV сохранён с BOM (так его открывает Excel).
    with open(VENUES_CSV, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            place_id = int(row["id"])
            name = row["name"]
            if place_id in existing_ids or name in existing_names:
                continue

            db.add(
                Place(
                    id=place_id,
                    name=name,
                    category=row["category"],
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                    avg_check_rub=int(row["avg_check_rub"]),
                    rating=float(row["rating"]),
                )
            )
            added += 1

    if added:
        db.commit()
    return added


def init_db() -> None:
    """Создаёт таблицы и при необходимости загружает места."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        added = seed_places(db)
        if added:
            print(f"[seed] Загружено мест из CSV: {added}")


if __name__ == "__main__":
    # Можно запустить вручную: python -m app.seed
    init_db()
    print("[seed] База данных готова.")
