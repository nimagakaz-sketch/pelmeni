from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from aiogram.types import Update
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.bot.bot import configure_bot_menu_button, create_bot_and_dispatcher
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, init_db
from app.services.pricing import PriceAggregatorService
from app.services.scheduler import build_scheduler
from app.services.scraper import RecipeScraperService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
settings = get_settings()

bot, dp = create_bot_and_dispatcher()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.media_dir.mkdir(parents=True, exist_ok=True)
    (settings.media_dir / "recipes").mkdir(parents=True, exist_ok=True)
    await init_db()

    # Cold-start: ensure today's menu and prices exist immediately
    try:
        async with AsyncSessionLocal() as db:
            scraper = RecipeScraperService()
            pricing = PriceAggregatorService()
            await scraper.run_daily_scrape(db)
            await pricing.refresh_all_active_prices(db)
    except Exception as exc:
        logger.exception("Initial menu warm-up failed: %s", exc)

    scheduler = build_scheduler(bot)
    scheduler.start()

    polling_task: asyncio.Task | None = None
    if bot and dp:
        await configure_bot_menu_button(bot)
        if settings.bot_use_webhook and settings.bot_webhook_url:
            await bot.set_webhook(settings.bot_webhook_url)
            logger.info("Telegram webhook set to %s", settings.bot_webhook_url)
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            polling_task = asyncio.create_task(
                dp.start_polling(bot, handle_signals=False)
            )
            logger.info("Telegram bot polling started")

    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        if polling_task:
            polling_task.cancel()
            try:
                await polling_task
            except asyncio.CancelledError:
                pass
        if bot:
            await bot.session.close()


app = FastAPI(
    title="AirFryer Daily Recipes TMA API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.media_dir.mkdir(parents=True, exist_ok=True)
app.mount(
    settings.media_base_url,
    StaticFiles(directory=str(settings.media_dir)),
    name="media",
)
app.include_router(api_router, prefix="/api/v1")


@app.post("/bot/webhook", include_in_schema=False)
async def telegram_webhook(request: Request) -> dict[str, bool]:
    if not bot or not dp:
        return {"ok": False}
    payload = await request.json()
    update = Update.model_validate(payload, context={"bot": bot})
    await dp.feed_update(bot, update)
    return {"ok": True}
