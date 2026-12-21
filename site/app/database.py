"""Подключение к базе данных SQLite через SQLAlchemy.

Проект небольшой, поэтому используется SQLite: база — это обычный файл
ufa.db рядом с проектом. SQLAlchemy даёт ORM: таблицы описываются классами
в models.py, а запросы пишутся через select() без ручного SQL.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import DB_URL

# check_same_thread=False нужен для SQLite: FastAPI может обрабатывать
# запросы в разных потоках, а один файл базы должен быть доступен всем.
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})

# Фабрика сессий. Сессия — это "рабочее пространство" для запросов к БД.
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """Базовый класс, от которого наследуются все модели."""


def get_db() -> Generator[Session, None, None]:
    """Выдаёт сессию БД на время одного запроса и закрывает её после.

    Используется как зависимость FastAPI: db: Session = Depends(get_db).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
