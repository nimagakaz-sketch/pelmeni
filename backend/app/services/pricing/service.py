from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Ingredient, Recipe, StoreChain, StorePrice
from app.services.pricing.adapters import (
    LentaAdapter,
    MagnitAdapter,
    PyaterochkaAdapter,
)
from app.services.pricing.base import BaseStoreAdapter, StoreProductMatch
from app.services.pricing.fallback import get_fallback_store_price


@dataclass
class IngredientStoreCost:
    ingredient_id: int
    name: str
    store: StoreChain
    product_name: str
    package_price_rub: float
    package_weight_g: float
    proportional_price_rub: float
    is_promo: bool
    is_fallback: bool


class PriceAggregatorService:
    """Aggregates daily retail prices across Magnit, Pyaterochka, and Lenta with DB caching."""

    def __init__(self, adapters: list[BaseStoreAdapter] | None = None) -> None:
        self.adapters: list[BaseStoreAdapter] = adapters or [
            MagnitAdapter(),
            PyaterochkaAdapter(),
            LentaAdapter(),
        ]

    async def ensure_prices_for_ingredients(
        self,
        db: AsyncSession,
        ingredients: list[Ingredient],
        force_refresh: bool = False,
    ) -> dict[tuple[int, StoreChain], StorePrice]:
        """Return fresh (24h cached) StorePrice rows for each ingredient & store."""
        if not ingredients:
            return {}

        settings = get_settings()
        ttl_cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.price_cache_ttl_hours)
        ing_ids = [i.id for i in ingredients]

        existing_rows = (
            await db.execute(select(StorePrice).where(StorePrice.ingredient_id.in_(ing_ids)))
        ).scalars().all()

        cache: dict[tuple[int, StoreChain], StorePrice] = {
            (row.ingredient_id, row.store): row for row in existing_rows
        }

        to_fetch: list[tuple[Ingredient, BaseStoreAdapter]] = []
        for ing in ingredients:
            for adapter in self.adapters:
                cached = cache.get((ing.id, adapter.store))
                if cached is None or force_refresh:
                    to_fetch.append((ing, adapter))
                else:
                    fetched = cached.fetched_at
                    if fetched.tzinfo is None:
                        fetched = fetched.replace(tzinfo=timezone.utc)
                    if fetched < ttl_cutoff:
                        to_fetch.append((ing, adapter))

        if to_fetch:
            proxy = settings.http_proxy or None
            async with httpx.AsyncClient(proxy=proxy) as client:
                results = await asyncio.gather(
                    *[
                        self._fetch_with_fallback(client, adapter, ing.name, settings.price_city)
                        for ing, adapter in to_fetch
                    ]
                )

            now = datetime.now(timezone.utc)
            for (ing, adapter), match in zip(to_fetch, results):
                existing = cache.get((ing.id, adapter.store))
                if existing:
                    existing.product_name = match.product_name
                    existing.product_url = match.product_url
                    existing.package_price_rub = match.package_price_rub
                    existing.package_weight_g = match.package_weight_g
                    existing.price_per_100g_rub = match.price_per_100g_rub
                    existing.is_promo = match.is_promo
                    existing.is_fallback = match.is_fallback
                    existing.fetched_at = now
                else:
                    row = StorePrice(
                        ingredient_id=ing.id,
                        store=adapter.store,
                        product_name=match.product_name,
                        product_url=match.product_url,
                        package_price_rub=match.package_price_rub,
                        package_weight_g=match.package_weight_g,
                        price_per_100g_rub=match.price_per_100g_rub,
                        is_promo=match.is_promo,
                        is_fallback=match.is_fallback,
                        fetched_at=now,
                    )
                    db.add(row)
                    cache[(ing.id, adapter.store)] = row
            await db.commit()

        return cache

    async def refresh_all_active_prices(self, db: AsyncSession) -> int:
        """Daily job to refresh prices for all ingredients in the database."""
        ingredients = (await db.execute(select(Ingredient))).scalars().all()
        await self.ensure_prices_for_ingredients(db, list(ingredients), force_refresh=True)
        return len(ingredients)

    async def _fetch_with_fallback(
        self,
        client: httpx.AsyncClient,
        adapter: BaseStoreAdapter,
        ingredient_name: str,
        city: str,
    ) -> StoreProductMatch:
        live = await adapter.search_product(client, ingredient_name, city=city)
        if live:
            return live
        return get_fallback_store_price(ingredient_name, adapter.store)

    def calculate_recipe_totals(
        self,
        recipe: Recipe,
        price_map: dict[tuple[int, StoreChain], StorePrice],
        servings: int | None = None,
    ) -> tuple[dict[StoreChain, float], StoreChain]:
        """Compute proportional basket total per store and detect cheapest store."""
        base_servings = max(recipe.servings, 1)
        target_servings = max(servings or base_servings, 1)
        scale = target_servings / base_servings

        totals: dict[StoreChain, float] = {store: 0.0 for store in StoreChain}
        for ri in recipe.ingredients:
            scaled_grams = ri.weight_grams * scale
            for store in StoreChain:
                sp = price_map.get((ri.ingredient_id, store))
                if sp:
                    cost = (sp.price_per_100g_rub / 100.0) * scaled_grams
                    totals[store] += cost

        rounded = {store: round(val, 2) for store, val in totals.items()}
        cheapest = min(rounded, key=lambda s: rounded[s])
        return rounded, cheapest
