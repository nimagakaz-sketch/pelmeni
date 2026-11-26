from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.pricing import PriceAggregatorService
from app.services.scraper import RecipeScraperService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/scrape-now")
async def trigger_scrape_now(
    force_refresh: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int]:
    """Manually trigger recipe scraping and store price refresh."""
    scraper = RecipeScraperService()
    pricing = PriceAggregatorService()
    scrape_stats = await scraper.run_daily_scrape(db, force_refresh=force_refresh)
    refreshed_ingredients = await pricing.refresh_all_active_prices(db)
    return {
        **scrape_stats,
        "refreshed_ingredients": refreshed_ingredients,
    }
