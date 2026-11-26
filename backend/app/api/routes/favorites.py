from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TelegramUserContext, get_current_tg_user
from app.core.database import get_db
from app.models import Recipe, RecipeIngredient, UserFavorite
from app.schemas.api import FavoriteToggleOut, RecipeSummaryOut
from app.services.pricing import PriceAggregatorService

router = APIRouter(prefix="/favorites", tags=["favorites"])


@router.get("", response_model=list[RecipeSummaryOut])
async def list_favorites(
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> list[RecipeSummaryOut]:
    rows = (
        await db.execute(
            select(UserFavorite)
            .where(UserFavorite.telegram_user_id == tg_user.telegram_id)
            .options(
                selectinload(UserFavorite.recipe)
                .selectinload(Recipe.ingredients)
                .selectinload(RecipeIngredient.ingredient)
            )
            .order_by(UserFavorite.created_at.desc())
        )
    ).scalars().all()

    pricing = PriceAggregatorService()
    all_ings = []
    seen: set[int] = set()
    for fav in rows:
        for ri in fav.recipe.ingredients:
            if ri.ingredient_id not in seen:
                seen.add(ri.ingredient_id)
                all_ings.append(ri.ingredient)

    price_map = await pricing.ensure_prices_for_ingredients(db, all_ings)

    out: list[RecipeSummaryOut] = []
    for fav in rows:
        recipe = fav.recipe
        totals, cheapest = pricing.calculate_recipe_totals(recipe, price_map)
        out.append(
            RecipeSummaryOut(
                id=recipe.id,
                title=recipe.title,
                description=recipe.description,
                image_path=recipe.image_path,
                meal_type=recipe.meal_type,
                airfryer_temp_c=recipe.airfryer_temp_c,
                airfryer_time_min=recipe.airfryer_time_min,
                servings=recipe.servings,
                calories_per_serving=recipe.calories_per_serving,
                min_basket_price_rub=totals[cheapest],
                cheapest_store=cheapest,
                store_totals_rub=totals,
                is_favorite=True,
            )
        )
    return out


@router.post("/{recipe_id}", response_model=FavoriteToggleOut)
async def toggle_favorite(
    recipe_id: int,
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> FavoriteToggleOut:
    recipe_exists = (
        await db.execute(select(Recipe.id).where(Recipe.id == recipe_id))
    ).scalar_one_or_none()
    if not recipe_exists:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found",
        )

    existing = (
        await db.execute(
            select(UserFavorite).where(
                UserFavorite.telegram_user_id == tg_user.telegram_id,
                UserFavorite.recipe_id == recipe_id,
            )
        )
    ).scalar_one_or_none()

    if existing:
        await db.execute(
            delete(UserFavorite).where(UserFavorite.id == existing.id)
        )
        await db.commit()
        return FavoriteToggleOut(recipe_id=recipe_id, is_favorite=False)

    db.add(UserFavorite(telegram_user_id=tg_user.telegram_id, recipe_id=recipe_id))
    await db.commit()
    return FavoriteToggleOut(recipe_id=recipe_id, is_favorite=True)
