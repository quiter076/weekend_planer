"""Модели базы данных (ORM).

Таблицы:
- places       — места отдыха (загружаются из CSV);
- saved_routes — сохранённые пользователем маршруты;
- route_stops  — остановки конкретного маршрута (связь маршрута и места).

Связи:
- у места может быть много остановок (Place.stops);
- у маршрута много остановок (SavedRoute.stops), они удаляются вместе с маршрутом.
"""

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .config import (
    CATEGORY_ICONS,
    CATEGORY_LABELS,
    DURATION_LABELS,
    TRANSPORT_LABELS,
    VISIT_MINUTES,
)
from .database import Base


class Place(Base):
    """Место отдыха: вершина графа маршрута."""

    __tablename__ = "places"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    avg_check_rub: Mapped[int] = mapped_column(Integer, default=0)
    rating: Mapped[float] = mapped_column(Float, default=0.0)

    # Обратная связь со остановками маршрутов.
    stops: Mapped[list["RouteStop"]] = relationship(back_populates="place")

    @property
    def category_label(self) -> str:
        """читаемое название категории (для шаблонов и API)."""
        return CATEGORY_LABELS.get(self.category, self.category)

    @property
    def category_icon(self) -> str:
        """Значок категории для красивого вывода."""
        return CATEGORY_ICONS.get(self.category, "📍")

    @property
    def is_free(self) -> bool:
        """Бесплатное ли место (нулевой средний чек)."""
        return self.avg_check_rub == 0

    @property
    def visit_minutes(self) -> int:
        """Сколько минут планировщик закладывает на визит в это место."""
        return VISIT_MINUTES.get(self.category, 60)


class SavedRoute(Base):
    """Сохранённый маршрут: параметры запроса и итоговые цифры."""

    __tablename__ = "saved_routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    duration: Mapped[str] = mapped_column(String(10), nullable=False)  # 2h / 3h / day
    transport: Mapped[str] = mapped_column(String(10), nullable=False)  # walk / car
    budget: Mapped[int] = mapped_column(Integer, default=0)
    total_minutes: Mapped[int] = mapped_column(Integer, default=0)
    total_cost: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    # Остановки маршрута. order_by задаёт порядок при чтении из БД,
    # cascade="all, delete-orphan" удаляет остановки вместе с маршрутом.
    # lazy="selectin" сразу подгружает остановки одним запросом — удобно для шаблонов.
    stops: Mapped[list["RouteStop"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteStop.position",
        lazy="selectin",
    )

    @property
    def duration_label(self) -> str:
        """Подпись длительности: «2 часа», «3 часа» или «Весь день»."""
        return DURATION_LABELS.get(self.duration, self.duration)

    @property
    def transport_label(self) -> str:
        """Подпись транспорта: «Пешком» или «На машине»."""
        return TRANSPORT_LABELS.get(self.transport, self.transport)


class RouteStop(Base):
    """Одна остановка сохранённого маршрута."""

    __tablename__ = "route_stops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("saved_routes.id", ondelete="CASCADE"), nullable=False
    )
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id"), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # номер по порядку
    arrival_time: Mapped[str] = mapped_column(String(5), nullable=False)  # "14:20"
    travel_minutes: Mapped[int] = mapped_column(Integer, default=0)  # дорога до места
    visit_minutes: Mapped[int] = mapped_column(Integer, default=0)  # время внутри

    route: Mapped["SavedRoute"] = relationship(back_populates="stops")
    place: Mapped["Place"] = relationship(back_populates="stops", lazy="joined")
