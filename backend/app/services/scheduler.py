from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.bot.bot import send_morning_digest
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.services.pricing import PriceAggregatorService
from app.services.scraper import RecipeScraperService

logger = logging.getLogger(__name__)


async def job_daily_scrape_and_prices() -> None:
    """00:00 MSK job: scrape new recipes, deduplicate 30d, and refresh store prices."""
    logger.info("Running scheduled daily recipe scrape and price refresh...")
    scraper = RecipeScraperService()
    pricing = PriceAggregatorService()
    async with AsyncSessionLocal() as db:
        stats = await scraper.run_daily_scrape(db)
        refreshed = await pricing.refresh_all_active_prices(db)
    logger.info("Daily scrape complete: %s, prices refreshed: %d", stats, refreshed)


async def job_morning_digest(bot: Bot | None) -> None:
    """08:30 MSK job: send daily recipe digest to subscribed users."""
    if not bot:
        return
    sent = await send_morning_digest(bot)
    logger.info("Morning digest sent to %d users", sent)


def build_scheduler(bot: Bot | None = None) -> AsyncIOScheduler:
    settings = get_settings()
    tz = ZoneInfo(settings.timezone)
    scheduler = AsyncIOScheduler(timezone=tz)

    scheduler.add_job(
        job_daily_scrape_and_prices,
        trigger=CronTrigger(
            hour=settings.daily_scrape_hour,
            minute=settings.daily_scrape_minute,
            timezone=tz,
        ),
        id="daily_scrape_and_prices",
        replace_existing=True,
    )

    scheduler.add_job(
        job_morning_digest,
        trigger=CronTrigger(
            hour=settings.morning_digest_hour,
            minute=settings.morning_digest_minute,
            timezone=tz,
        ),
        args=[bot],
        id="morning_digest",
        replace_existing=True,
    )
    return scheduler
