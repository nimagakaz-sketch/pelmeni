from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    DailyMenu,
    Ingredient,
    MealType,
    NutritionSource,
    Recipe,
    RecipeIngredient,
)
from app.services.nutrition import (
    calculate_nutrition,
    estimate_nutrition_with_llm,
    normalize_ingredient,
)
from app.services.scraper.base import (
    BaseRecipeSourceAdapter,
    ScrapedRecipe,
    classify_meal_type,
    download_recipe_image,
    normalize_title,
)
from app.services.scraper.seed_recipes import get_fallback_airfryer_recipes
from app.services.scraper.sources import (
    EdimDomaAdapter,
    Menu1000Adapter,
    PovarenokAdapter,
    RussianFoodAdapter,
)

logger = logging.getLogger(__name__)


class RecipeScraperService:
    """Orchestrates daily Air Fryer recipe scraping, normalization, KBJU, and 30-day dedup."""

    MIN_PER_MEAL = 3
    MAX_PER_MEAL = 5
    DEDUP_DAYS = 30

    def __init__(self, adapters: list[BaseRecipeSourceAdapter] | None = None) -> None:
        self.adapters: list[BaseRecipeSourceAdapter] = adapters or [
            Menu1000Adapter(),
            PovarenokAdapter(),
            RussianFoodAdapter(),
            EdimDomaAdapter(),
        ]

    def current_msk_date(self) -> date:
        settings = get_settings()
        tz = ZoneInfo(settings.timezone)
        return datetime.now(tz).date()

    async def run_daily_scrape(
        self,
        db: AsyncSession,
        target_date: date | None = None,
        force_refresh: bool = False,
    ) -> dict[str, int]:
        """Scrape fresh recipes, deduplicate for 30 days, and build today's DailyMenu."""
        menu_date = target_date or self.current_msk_date()

        existing_today = (
            await db.execute(select(DailyMenu).where(DailyMenu.menu_date == menu_date))
        ).scalars().all()
        if existing_today and not force_refresh:
            breakfast_cnt = sum(1 for m in existing_today if m.meal_type == MealType.BREAKFAST)
            lunch_cnt = sum(1 for m in existing_today if m.meal_type == MealType.LUNCH)
            if breakfast_cnt >= self.MIN_PER_MEAL and lunch_cnt >= self.MIN_PER_MEAL:
                return {"breakfast": breakfast_cnt, "lunch": lunch_cnt, "newly_scraped": 0}

        if force_refresh and existing_today:
            await db.execute(delete(DailyMenu).where(DailyMenu.menu_date == menu_date))
            await db.commit()

        scraped_pool = await self._scrape_all_sources(limit_per_source=6)
        saved_recipes: list[Recipe] = []

        async with httpx.AsyncClient() as img_client:
            for item in scraped_pool:
                if not self._is_airfryer_recipe(item):
                    continue
                if await self._is_duplicate_recent(db, item.source_url, item.title):
                    continue
                recipe = await self._persist_scraped_recipe(db, img_client, item)
                if recipe:
                    saved_recipes.append(recipe)

        breakfasts = [r for r in saved_recipes if r.meal_type == MealType.BREAKFAST]
        lunches = [r for r in saved_recipes if r.meal_type == MealType.LUNCH]

        # If live scraping returned fewer than MIN_PER_MEAL for either category,
        # top up from older unused DB recipes (>30 days) or curated fallback recipes.
        if len(breakfasts) < self.MIN_PER_MEAL or len(lunches) < self.MIN_PER_MEAL:
            await self._top_up_from_fallback(db, breakfasts, lunches)

        selected_breakfast = breakfasts[: self.MAX_PER_MEAL]
        selected_lunch = lunches[: self.MAX_PER_MEAL]

        await self._assign_daily_menu(db, menu_date, MealType.BREAKFAST, selected_breakfast)
        await self._assign_daily_menu(db, menu_date, MealType.LUNCH, selected_lunch)
        await db.commit()

        return {
            "breakfast": len(selected_breakfast),
            "lunch": len(selected_lunch),
            "newly_scraped": len(saved_recipes),
        }

    async def _scrape_all_sources(self, limit_per_source: int = 6) -> list[ScrapedRecipe]:
        async with httpx.AsyncClient() as client:
            tasks = [
                adapter.fetch_recipes(client, limit=limit_per_source)
                for adapter in self.adapters
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        merged: list[ScrapedRecipe] = []
        seen_urls: set[str] = set()
        for res in results:
            if isinstance(res, Exception):
                logger.warning("Adapter failed during scrape: %s", res)
                continue
            for item in res:
                if item.source_url not in seen_urls:
                    seen_urls.add(item.source_url)
                    merged.append(item)
        return merged

    def _is_airfryer_recipe(self, item: ScrapedRecipe) -> bool:
        """Verify that a scraped dish is genuinely meant for an Air Fryer."""
        corpus = " ".join(
            [
                item.title,
                item.description or "",
                item.source_url,
                *(s.text for s in item.steps),
            ]
        ).lower()
        return "аэрогрил" in corpus or "aerogril" in corpus or "airfryer" in corpus

    async def _is_duplicate_recent(
        self,
        db: AsyncSession,
        source_url: str,
        title: str,
    ) -> bool:
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.DEDUP_DAYS)
        norm = normalize_title(title)
        stmt = select(Recipe.id).where(
            or_(
                Recipe.source_url == source_url,
                (Recipe.normalized_title == norm) & (Recipe.scraped_at >= cutoff),
            )
        )
        return (await db.execute(stmt)).scalar_one_or_none() is not None

    async def _persist_scraped_recipe(
        self,
        db: AsyncSession,
        img_client: httpx.AsyncClient,
        item: ScrapedRecipe,
    ) -> Recipe | None:
        if not item.ingredients or not item.steps:
            return None

        normalized_ings = [
            normalize_ingredient(ing.name, ing.amount) for ing in item.ingredients
        ]

        parsed_kbju = item.parsed_kbju_per_100g
        nutrition_source_override: NutritionSource | None = None
        if not parsed_kbju:
            llm_kbju = await estimate_nutrition_with_llm(
                item.title,
                [f"{i.raw_name} ({i.raw_amount or ''})" for i in normalized_ings],
                servings=item.servings,
            )
            if llm_kbju and llm_kbju.get("calories", 0) > 0:
                parsed_kbju = llm_kbju
                nutrition_source_override = NutritionSource.LLM

        summary = calculate_nutrition(
            normalized_ings,
            servings=item.servings,
            parsed_per_100g=parsed_kbju,
        )
        if nutrition_source_override:
            summary.source = nutrition_source_override

        meal_type = item.meal_type or classify_meal_type(item.title, item.description or "")
        image_path = await download_recipe_image(
            img_client,
            item.image_url,
            recipe_key=item.source_url,
            title=item.title,
        )

        recipe = Recipe(
            title=item.title[:255],
            normalized_title=normalize_title(item.title)[:255],
            source_url=item.source_url[:1024],
            source_site=item.source_site[:100],
            description=item.description,
            image_url=item.image_url,
            image_path=image_path,
            meal_type=meal_type,
            airfryer_temp_c=item.airfryer_temp_c or 180,
            airfryer_time_min=item.airfryer_time_min or 15,
            servings=max(item.servings, 1),
            total_weight_g=summary.total_weight_g,
            calories_per_100g=summary.calories_per_100g,
            protein_per_100g=summary.protein_per_100g,
            fat_per_100g=summary.fat_per_100g,
            carbs_per_100g=summary.carbs_per_100g,
            calories_per_serving=summary.calories_per_serving,
            protein_per_serving=summary.protein_per_serving,
            fat_per_serving=summary.fat_per_serving,
            carbs_per_serving=summary.carbs_per_serving,
            nutrition_source=summary.source,
            steps=[
                {"step": s.step, "text": s.text, "image_path": None}
                for s in item.steps
            ],
            scraped_at=datetime.now(timezone.utc),
        )
        db.add(recipe)
        await db.flush()

        for idx, norm_ing in enumerate(normalized_ings):
            ing_obj = await self._get_or_create_ingredient(db, norm_ing)
            db.add(
                RecipeIngredient(
                    recipe_id=recipe.id,
                    ingredient_id=ing_obj.id,
                    raw_name=norm_ing.raw_name[:255],
                    raw_amount=norm_ing.raw_amount[:100] if norm_ing.raw_amount else None,
                    amount_value=norm_ing.amount_value,
                    unit=norm_ing.unit,
                    weight_grams=norm_ing.weight_grams,
                    is_optional=norm_ing.is_optional,
                    sort_order=idx,
                )
            )
        await db.flush()
        return recipe

    async def _get_or_create_ingredient(self, db: AsyncSession, norm_ing) -> Ingredient:
        stmt = select(Ingredient).where(Ingredient.name == norm_ing.canonical_name)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            return existing

        ing = Ingredient(
            name=norm_ing.canonical_name[:255],
            category=norm_ing.category,
            default_unit=norm_ing.unit,
            avg_piece_weight_g=norm_ing.avg_piece_weight_g,
            kcal_per_100g=norm_ing.kcal_per_100g,
            protein_per_100g=norm_ing.protein_per_100g,
            fat_per_100g=norm_ing.fat_per_100g,
            carbs_per_100g=norm_ing.carbs_per_100g,
        )
        db.add(ing)
        await db.flush()
        return ing

    async def _top_up_from_fallback(
        self,
        db: AsyncSession,
        breakfasts: list[Recipe],
        lunches: list[Recipe],
    ) -> None:
        async with httpx.AsyncClient() as img_client:
            for item in get_fallback_airfryer_recipes():
                target_list = breakfasts if item.meal_type == MealType.BREAKFAST else lunches
                if len(target_list) >= self.MIN_PER_MEAL + 1:
                    continue

                existing = (
                    await db.execute(select(Recipe).where(Recipe.source_url == item.source_url))
                ).scalar_one_or_none()
                if existing:
                    if existing.id not in {r.id for r in target_list}:
                        target_list.append(existing)
                    continue

                persisted = await self._persist_scraped_recipe(db, img_client, item)
                if persisted:
                    target_list.append(persisted)

    async def _assign_daily_menu(
        self,
        db: AsyncSession,
        menu_date: date,
        meal_type: MealType,
        recipes: list[Recipe],
    ) -> None:
        existing_ids = set(
            (
                await db.execute(
                    select(DailyMenu.recipe_id).where(
                        DailyMenu.menu_date == menu_date,
                        DailyMenu.meal_type == meal_type,
                    )
                )
            ).scalars().all()
        )
        for idx, recipe in enumerate(recipes):
            if recipe.id in existing_ids:
                continue
            db.add(
                DailyMenu(
                    menu_date=menu_date,
                    meal_type=meal_type,
                    recipe_id=recipe.id,
                    position=idx,
                )
            )
