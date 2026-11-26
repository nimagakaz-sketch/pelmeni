from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import MealType, NutritionSource, StoreChain


class StorePriceItemOut(BaseModel):
    store: StoreChain
    product_name: str
    product_url: str | None = None
    package_price_rub: float
    package_weight_g: float
    proportional_price_rub: float
    is_promo: bool = False
    is_fallback: bool = False


class RecipeIngredientOut(BaseModel):
    id: int
    ingredient_id: int
    name: str
    raw_name: str
    raw_amount: str | None = None
    weight_grams: float
    is_optional: bool = False
    prices: dict[StoreChain, StorePriceItemOut]


class NutritionBlockOut(BaseModel):
    calories_per_100g: float
    protein_per_100g: float
    fat_per_100g: float
    carbs_per_100g: float
    calories_per_serving: float
    protein_per_serving: float
    fat_per_serving: float
    carbs_per_serving: float
    total_weight_g: float
    source: NutritionSource


class RecipeSummaryOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    image_path: str | None = None
    meal_type: MealType
    airfryer_temp_c: int | None = None
    airfryer_time_min: int | None = None
    servings: int
    calories_per_serving: float
    min_basket_price_rub: float
    cheapest_store: StoreChain
    store_totals_rub: dict[StoreChain, float]
    is_favorite: bool = False


class RecipeDetailOut(RecipeSummaryOut):
    source_url: str
    source_site: str
    nutrition: NutritionBlockOut
    ingredients: list[RecipeIngredientOut]
    steps: list[dict[str, Any]]


class DailyMenuOut(BaseModel):
    menu_date: date
    breakfast: list[RecipeSummaryOut]
    lunch: list[RecipeSummaryOut]


class FavoriteToggleOut(BaseModel):
    recipe_id: int
    is_favorite: bool


class ShoppingListAddIn(BaseModel):
    recipe_id: int | None = None
    items: list[dict[str, Any]] = Field(
        ...,
        description="List of {ingredient_id, title, weight_grams, amount_display}",
    )


class ShoppingListItemOut(BaseModel):
    id: int
    recipe_id: int | None = None
    ingredient_id: int
    title: str
    weight_grams: float
    amount_display: str | None = None
    is_checked: bool
    prices: dict[StoreChain, StorePriceItemOut]
    created_at: datetime


class ShoppingListOut(BaseModel):
    items: list[ShoppingListItemOut]
    store_totals_rub: dict[StoreChain, float]
    cheapest_store: StoreChain


class UserSettingsOut(BaseModel):
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    daily_digest_enabled: bool
    preferred_store: StoreChain


class UserSettingsUpdateIn(BaseModel):
    daily_digest_enabled: bool | None = None
    preferred_store: StoreChain | None = None
