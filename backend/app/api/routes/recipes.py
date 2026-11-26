from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TelegramUserContext, get_current_tg_user
from app.core.database import get_db
from app.models import Recipe, RecipeIngredient, StoreChain, UserFavorite
from app.schemas.api import (
    NutritionBlockOut,
    RecipeDetailOut,
    RecipeIngredientOut,
    StorePriceItemOut,
)
from app.services.pricing import PriceAggregatorService

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("/{recipe_id}", response_model=RecipeDetailOut)
async def get_recipe_detail(
    recipe_id: int,
    servings: int | None = Query(default=None, ge=1, le=12),
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> RecipeDetailOut:
    recipe = (
        await db.execute(
            select(Recipe)
            .where(Recipe.id == recipe_id)
            .options(
                selectinload(Recipe.ingredients).selectinload(RecipeIngredient.ingredient)
            )
        )
    ).scalar_one_or_none()

    if not recipe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found",
        )

    pricing = PriceAggregatorService()
    ingredients_objs = [ri.ingredient for ri in recipe.ingredients]
    price_map = await pricing.ensure_prices_for_ingredients(db, ingredients_objs)

    target_servings = servings or recipe.servings
    scale = target_servings / max(recipe.servings, 1)
    totals, cheapest = pricing.calculate_recipe_totals(
        recipe, price_map, servings=target_servings
    )

    is_fav = (
        await db.execute(
            select(UserFavorite.id).where(
                UserFavorite.telegram_user_id == tg_user.telegram_id,
                UserFavorite.recipe_id == recipe.id,
            )
        )
    ).scalar_one_or_none() is not None

    ingredients_out: list[RecipeIngredientOut] = []
    for ri in recipe.ingredients:
        scaled_grams = round(ri.weight_grams * scale, 1)
        store_prices: dict[StoreChain, StorePriceItemOut] = {}
        for store in StoreChain:
            sp = price_map.get((ri.ingredient_id, store))
            if sp:
                prop_price = round((sp.price_per_100g_rub / 100.0) * scaled_grams, 2)
                store_prices[store] = StorePriceItemOut(
                    store=store,
                    product_name=sp.product_name,
                    product_url=sp.product_url,
                    package_price_rub=sp.package_price_rub,
                    package_weight_g=sp.package_weight_g,
                    proportional_price_rub=prop_price,
                    is_promo=sp.is_promo,
                    is_fallback=sp.is_fallback,
                )
        ingredients_out.append(
            RecipeIngredientOut(
                id=ri.id,
                ingredient_id=ri.ingredient_id,
                name=ri.ingredient.name,
                raw_name=ri.raw_name,
                raw_amount=ri.raw_amount,
                weight_grams=scaled_grams,
                is_optional=ri.is_optional,
                prices=store_prices,
            )
        )

    return RecipeDetailOut(
        id=recipe.id,
        title=recipe.title,
        description=recipe.description,
        image_path=recipe.image_path,
        meal_type=recipe.meal_type,
        airfryer_temp_c=recipe.airfryer_temp_c,
        airfryer_time_min=recipe.airfryer_time_min,
        servings=target_servings,
        calories_per_serving=recipe.calories_per_serving,
        min_basket_price_rub=totals[cheapest],
        cheapest_store=cheapest,
        store_totals_rub=totals,
        is_favorite=is_fav,
        source_url=recipe.source_url,
        source_site=recipe.source_site,
        nutrition=NutritionBlockOut(
            calories_per_100g=recipe.calories_per_100g,
            protein_per_100g=recipe.protein_per_100g,
            fat_per_100g=recipe.fat_per_100g,
            carbs_per_100g=recipe.carbs_per_100g,
            calories_per_serving=recipe.calories_per_serving,
            protein_per_serving=recipe.protein_per_serving,
            fat_per_serving=recipe.fat_per_serving,
            carbs_per_serving=recipe.carbs_per_serving,
            total_weight_g=round((recipe.total_weight_g or 300.0) * scale, 1),
            source=recipe.nutrition_source,
        ),
        ingredients=ingredients_out,
        steps=recipe.steps or [],
    )
