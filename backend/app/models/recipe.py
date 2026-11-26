from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import IngredientUnit, MealType, NutritionSource

if TYPE_CHECKING:
    from app.models.menu import DailyMenu
    from app.models.store import StorePrice
    from app.models.user import UserFavorite


JSONType = JSON().with_variant(JSONB(), "postgresql")


class Recipe(Base):
    """Parsed Air Fryer recipe with normalized nutrition and cooking parameters."""

    __tablename__ = "recipes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True,
        comment="Lowercased canonical title used for 30-day deduplication",
    )
    source_url: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    source_site: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Media
    image_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    image_path: Mapped[str | None] = mapped_column(
        String(512),
        nullable=True,
        comment="Local or S3 relative path to avoid external hotlink blocks",
    )

    # Classification & Air Fryer parameters
    meal_type: Mapped[MealType] = mapped_column(
        SAEnum(MealType, native_enum=False, length=32),
        nullable=False,
        index=True,
    )
    airfryer_temp_c: Mapped[int | None] = mapped_column(Integer, nullable=True)
    airfryer_time_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    servings: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    total_weight_g: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Nutrition per 100 g
    calories_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    protein_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fat_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    carbs_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # Nutrition per 1 serving
    calories_per_serving: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    protein_per_serving: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fat_per_serving: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    carbs_per_serving: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    nutrition_source: Mapped[NutritionSource] = mapped_column(
        SAEnum(NutritionSource, native_enum=False, length=32),
        nullable=False,
        default=NutritionSource.CALCULATED,
    )

    # Step-by-step instructions: [{"step": 1, "text": "...", "image_path": "..."}]
    steps: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, nullable=False, default=list
    )

    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="recipe",
        cascade="all, delete-orphan",
        order_by="RecipeIngredient.sort_order",
    )
    daily_menus: Mapped[list[DailyMenu]] = relationship(
        back_populates="recipe",
        cascade="all, delete-orphan",
    )
    favorites: Mapped[list[UserFavorite]] = relationship(
        back_populates="recipe",
        cascade="all, delete-orphan",
    )


class Ingredient(Base):
    """Canonical ingredient dictionary entry with base nutrition per 100 g."""

    __tablename__ = "ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    default_unit: Mapped[IngredientUnit] = mapped_column(
        SAEnum(IngredientUnit, native_enum=False, length=16),
        nullable=False,
        default=IngredientUnit.GRAM,
    )
    avg_piece_weight_g: Mapped[float | None] = mapped_column(Float, nullable=True)

    kcal_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    protein_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fat_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    carbs_per_100g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    recipe_ingredients: Mapped[list[RecipeIngredient]] = relationship(
        back_populates="ingredient"
    )
    store_prices: Mapped[list[StorePrice]] = relationship(
        back_populates="ingredient",
        cascade="all, delete-orphan",
    )


class RecipeIngredient(Base):
    """Association between a Recipe and a normalized Ingredient with exact gram weights."""

    __tablename__ = "recipe_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipe_id: Mapped[int] = mapped_column(
        ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ingredient_id: Mapped[int] = mapped_column(
        ForeignKey("ingredients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    raw_name: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_amount: Mapped[str | None] = mapped_column(String(100), nullable=True)
    amount_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[IngredientUnit] = mapped_column(
        SAEnum(IngredientUnit, native_enum=False, length=16),
        nullable=False,
        default=IngredientUnit.GRAM,
    )
    weight_grams: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.0,
        comment="Normalized weight in grams for nutrition and proportional store cost",
    )
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    recipe: Mapped[Recipe] = relationship(back_populates="ingredients")
    ingredient: Mapped[Ingredient] = relationship(back_populates="recipe_ingredients")
