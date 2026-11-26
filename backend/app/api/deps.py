from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from urllib.parse import parse_qsl

from fastapi import Header, HTTPException, status

from app.core.config import get_settings


@dataclass
class TelegramUserContext:
    telegram_id: int
    username: str | None = None
    first_name: str | None = None


def verify_telegram_init_data(init_data: str, bot_token: str) -> TelegramUserContext | None:
    """Verify Telegram Mini App initData signature per Telegram specification."""
    if not init_data or not bot_token:
        return None
    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)
        if not received_hash:
            return None

        data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
        computed_hash = hmac.new(
            secret_key, data_check_string.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(computed_hash, received_hash):
            return None

        user_raw = parsed.get("user")
        if not user_raw:
            return None
        user_obj = json.loads(user_raw)
        return TelegramUserContext(
            telegram_id=int(user_obj["id"]),
            username=user_obj.get("username"),
            first_name=user_obj.get("first_name"),
        )
    except Exception:
        return None


async def get_current_tg_user(
    x_telegram_init_data: str | None = Header(default=None),
    x_telegram_user_id: int | None = Header(default=None),
) -> TelegramUserContext:
    """Resolve current Telegram user from verified WebApp initData or local dev header."""
    settings = get_settings()

    if x_telegram_init_data:
        verified = verify_telegram_init_data(x_telegram_init_data, settings.bot_token)
        if verified:
            return verified
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Telegram WebApp initData signature",
        )

    # Local browser preview / dev fallback
    if x_telegram_user_id is not None and x_telegram_user_id > 0:
        return TelegramUserContext(telegram_id=x_telegram_user_id)

    return TelegramUserContext(telegram_id=991615028, first_name="Гость")
