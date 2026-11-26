from __future__ import annotations

import logging
from datetime import date

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Message,
    WebAppInfo,
)
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models import DailyMenu, MealType, User
from app.services.scraper import RecipeScraperService

logger = logging.getLogger(__name__)
bot_router = Router()


def build_main_keyboard(digest_enabled: bool, webapp_url: str) -> InlineKeyboardMarkup:
    digest_label = (
        "🔔 Утренняя рассылка: ВКЛ"
        if digest_enabled
        else "🔕 Утренняя рассылка: ВЫКЛ"
    )
    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url.startswith("https://"):
        rows.append(
            [
                InlineKeyboardButton(
                    text="🍳 Открыть меню дня",
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text=digest_label,
                callback_data="toggle_digest",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _upsert_user(message: Message) -> User:
    tg_user = message.from_user
    async with AsyncSessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.telegram_id == tg_user.id))
        ).scalar_one_or_none()
        if user:
            user.username = tg_user.username
            user.first_name = tg_user.first_name
        else:
            user = User(
                telegram_id=tg_user.id,
                username=tg_user.username,
                first_name=tg_user.first_name,
                daily_digest_enabled=True,
            )
            db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


@bot_router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if not message.from_user:
        return
    settings = get_settings()
    user = await _upsert_user(message)

    greeting = (
        f"Привет, <b>{message.from_user.first_name or 'шеф'}</b>! 👋\n\n"
        "Я каждый день собираю свежие рецепты для <b>аэрогриля</b>, считаю КБЖУ "
        "и сравниваю цены на продукты в <b>Магните</b>, <b>Пятёрочке</b> и <b>Ленте</b>.\n\n"
        "Нажми кнопку ниже, чтобы открыть меню на сегодня 👇"
    )
    if not settings.webapp_url.startswith("https://"):
        greeting += f"\n\n<i>Локальный адрес Mini App:</i> <code>{settings.webapp_url}</code>"

    await message.answer(
        greeting,
        reply_markup=build_main_keyboard(user.daily_digest_enabled, settings.webapp_url),
    )


@bot_router.message(Command("menu"))
async def cmd_menu(message: Message) -> None:
    if not message.from_user:
        return
    settings = get_settings()
    user = await _upsert_user(message)
    text = await format_daily_digest_text()
    await message.answer(
        text,
        reply_markup=build_main_keyboard(user.daily_digest_enabled, settings.webapp_url),
    )


@bot_router.message(Command("settings"))
async def cmd_settings(message: Message) -> None:
    if not message.from_user:
        return
    settings = get_settings()
    user = await _upsert_user(message)
    status_str = "включена (08:30 МСК)" if user.daily_digest_enabled else "отключена"
    await message.answer(
        f"⚙️ <b>Настройки</b>\nУтренняя рассылка блюд дня сейчас <b>{status_str}</b>.",
        reply_markup=build_main_keyboard(user.daily_digest_enabled, settings.webapp_url),
    )


@bot_router.callback_query(F.data == "toggle_digest")
async def cb_toggle_digest(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    settings = get_settings()
    async with AsyncSessionLocal() as db:
        user = (
            await db.execute(select(User).where(User.telegram_id == callback.from_user.id))
        ).scalar_one_or_none()
        if not user:
            user = User(
                telegram_id=callback.from_user.id,
                username=callback.from_user.username,
                first_name=callback.from_user.first_name,
                daily_digest_enabled=True,
            )
            db.add(user)
        else:
            user.daily_digest_enabled = not user.daily_digest_enabled
        await db.commit()
        enabled = user.daily_digest_enabled

    if callback.message:
        await callback.message.edit_reply_markup(
            reply_markup=build_main_keyboard(enabled, settings.webapp_url)
        )
    await callback.answer(
        "Утренняя рассылка включена ✅" if enabled else "Утренняя рассылка отключена 🔕"
    )


async def format_daily_digest_text(target_date: date | None = None) -> str:
    scraper = RecipeScraperService()
    menu_date = target_date or scraper.current_msk_date()
    async with AsyncSessionLocal() as db:
        rows = (
            await db.execute(
                select(DailyMenu)
                .where(DailyMenu.menu_date == menu_date)
                .options(selectinload(DailyMenu.recipe))
                .order_by(DailyMenu.position.asc())
            )
        ).scalars().all()

    breakfasts = [r.recipe for r in rows if r.meal_type == MealType.BREAKFAST]
    lunches = [r.recipe for r in rows if r.meal_type == MealType.LUNCH]

    lines = [f"🔥 <b>Меню аэрогриля на {menu_date.strftime('%d.%m.%Y')}</b>\n"]
    if breakfasts:
        lines.append("<b>☀️ Завтрак:</b>")
        for r in breakfasts:
            lines.append(
                f"• {r.title} ({r.airfryer_temp_c or 180}°C · {r.airfryer_time_min or 15} мин · {int(r.calories_per_serving)} ккал)"
            )
        lines.append("")
    if lunches:
        lines.append("<b>🍽 Обед:</b>")
        for r in lunches:
            lines.append(
                f"• {r.title} ({r.airfryer_temp_c or 180}°C · {r.airfryer_time_min or 15} мин · {int(r.calories_per_serving)} ккал)"
            )
    if not breakfasts and not lunches:
        lines.append("Свежие рецепты уже готовятся! Откройте приложение чуть позже.")
    return "\n".join(lines)


async def send_morning_digest(bot: Bot) -> int:
    """Broadcast daily breakfast & lunch digest to subscribed users."""
    settings = get_settings()
    text = await format_daily_digest_text()
    async with AsyncSessionLocal() as db:
        users = (
            await db.execute(select(User).where(User.daily_digest_enabled.is_(True)))
        ).scalars().all()

    sent = 0
    for user in users:
        try:
            await bot.send_message(
                chat_id=user.telegram_id,
                text=text,
                reply_markup=build_main_keyboard(True, settings.webapp_url),
            )
            sent += 1
        except Exception as exc:
            logger.warning("Failed sending digest to %s: %s", user.telegram_id, exc)
    return sent


def create_bot_and_dispatcher() -> tuple[Bot | None, Dispatcher | None]:
    settings = get_settings()
    if not settings.bot_token or settings.bot_token.startswith("1234567890:"):
        logger.warning("BOT_TOKEN is not configured; Telegram bot startup skipped.")
        return None, None

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(bot_router)
    return bot, dp


async def configure_bot_menu_button(bot: Bot) -> None:
    settings = get_settings()
    if settings.webapp_url.startswith("https://"):
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Меню",
                    web_app=WebAppInfo(url=settings.webapp_url),
                )
            )
        except Exception as exc:
            logger.warning("Could not set chat menu button: %s", exc)
