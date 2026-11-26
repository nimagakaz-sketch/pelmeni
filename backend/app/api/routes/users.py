from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TelegramUserContext, get_current_tg_user
from app.core.database import get_db
from app.models import User
from app.schemas.api import UserSettingsOut, UserSettingsUpdateIn

router = APIRouter(prefix="/users", tags=["users"])


async def _get_or_create_user(db: AsyncSession, tg_user: TelegramUserContext) -> User:
    user = (
        await db.execute(select(User).where(User.telegram_id == tg_user.telegram_id))
    ).scalar_one_or_none()
    if user:
        if tg_user.username and user.username != tg_user.username:
            user.username = tg_user.username
        if tg_user.first_name and user.first_name != tg_user.first_name:
            user.first_name = tg_user.first_name
        await db.commit()
        return user

    user = User(
        telegram_id=tg_user.telegram_id,
        username=tg_user.username,
        first_name=tg_user.first_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me", response_model=UserSettingsOut)
async def get_my_settings(
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> UserSettingsOut:
    user = await _get_or_create_user(db, tg_user)
    return UserSettingsOut(
        telegram_id=user.telegram_id,
        username=user.username,
        first_name=user.first_name,
        daily_digest_enabled=user.daily_digest_enabled,
        preferred_store=user.preferred_store,
    )


@router.patch("/me", response_model=UserSettingsOut)
async def update_my_settings(
    payload: UserSettingsUpdateIn,
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> UserSettingsOut:
    user = await _get_or_create_user(db, tg_user)
    if payload.daily_digest_enabled is not None:
        user.daily_digest_enabled = payload.daily_digest_enabled
    if payload.preferred_store is not None:
        user.preferred_store = payload.preferred_store
    await db.commit()
    await db.refresh(user)
    return UserSettingsOut(
        telegram_id=user.telegram_id,
        username=user.username,
        first_name=user.first_name,
        daily_digest_enabled=user.daily_digest_enabled,
        preferred_store=user.preferred_store,
    )
