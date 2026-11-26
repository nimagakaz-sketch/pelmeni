from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import StoreChain

if TYPE_CHECKING:
    from app.models.recipe import Ingredient


class StorePrice(Base):
    """Daily cached retail price for a normalized ingredient in a retail chain."""

    __tablename__ = "store_prices"
    __table_args__ = (
        UniqueConstraint(
            "ingredient_id",
            "store",
            name="uq_store_price_ingredient_store",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    store: Mapped[StoreChain] = mapped_column(
        SAEnum(StoreChain, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    product_name: Mapped[str] = mapped_column(String(255), nullable=False)
    product_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    package_price_rub: Mapped[float] = mapped_column(Float, nullable=False)
    package_weight_g: Mapped[float] = mapped_column(Float, nullable=False)
    price_per_100g_rub: Mapped[float] = mapped_column(Float, nullable=False)

    is_promo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_fallback: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="True when realistic RF baseline price is used instead of live store API",
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    ingredient: Mapped[Ingredient] = relationship(back_populates="store_prices")
