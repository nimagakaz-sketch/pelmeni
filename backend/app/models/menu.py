from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import MealType

if TYPE_CHECKING:
    from app.models.recipe import Recipe


class DailyMenu(Base):
    """Curated daily lineup of 3-5 breakfast and 3-5 lunch Air Fryer recipes."""

    __tablename__ = "daily_menus"
    __table_args__ = (
        UniqueConstraint(
            "menu_date",
            "meal_type",
            "recipe_id",
            name="uq_daily_menu_date_meal_recipe",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    menu_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    meal_type: Mapped[MealType] = mapped_column(
        SAEnum(MealType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    recipe: Mapped[Recipe] = relationship(back_populates="daily_menus")
