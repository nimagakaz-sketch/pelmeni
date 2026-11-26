from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TelegramUserContext, get_current_tg_user
from app.core.database import get_db
from app.models import DailyMenu, MealType, Recipe, RecipeIngredient, StoreChain, UserFavorite
from app.schemas.api import DailyMenuOut, RecipeSummaryOut
from app.services.pricing import PriceAggregatorService
from app.services.scraper import RecipeScraperService

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("/today", response_model=DailyMenuOut)
async def get_today_menu(
    menu_date: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> DailyMenuOut:
    scraper = RecipeScraperService()
    pricing = PriceAggregatorService()
    target_date = menu_date or scraper.current_msk_date()

    # Ensure today's menu exists on cold start
    existing = (
        await db.execute(select(DailyMenu.id).where(DailyMenu.menu_date == target_date))
    ).first()
    if not existing:
        await scraper.run_daily_scrape(db, target_date=target_date)

    rows = (
        await db.execute(
            select(DailyMenu)
            .where(DailyMenu.menu_date == target_date)
            .options(
                selectinload(DailyMenu.recipe)
                .selectinload(Recipe.ingredients)
                .selectinload(RecipeIngredient.ingredient)
            )
            .order_by(DailyMenu.position.asc())
        )
    ).scalars().all()

    all_ingredients = []
    seen_ing_ids: set[int] = set()
    for row in rows:
        for ri in row.recipe.ingredients:
            if ri.ingredient_id not in seen_ing_ids:
                seen_ing_ids.add(ri.ingredient_id)
                all_ingredients.append(ri.ingredient)

    price_map = await pricing.ensure_prices_for_ingredients(db, all_ingredients)

    fav_ids = set(
        (
            await db.execute(
                select(UserFavorite.recipe_id).where(
                    UserFavorite.telegram_user_id == tg_user.telegram_id
                )
            )
        ).scalars().all()
    )

    breakfast: list[RecipeSummaryOut] = []
    lunch: list[RecipeSummaryOut] = []

    for row in rows:
        recipe = row.recipe
        totals, cheapest = pricing.calculate_recipe_totals(recipe, price_map)
        summary = RecipeSummaryOut(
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
            is_favorite=recipe.id in fav_ids,
        )
        if row.meal_type == MealType.BREAKFAST:
            breakfast.append(summary)
        else:
            lunch.append(summary)

    return DailyMenuOut(menu_date=target_date, breakfast=breakfast, lunch=lunch)
