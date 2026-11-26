from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TelegramUserContext, get_current_tg_user
from app.core.database import get_db
from app.models import Ingredient, ShoppingListItem, StoreChain
from app.schemas.api import (
    ShoppingListAddIn,
    ShoppingListItemOut,
    ShoppingListOut,
    StorePriceItemOut,
)
from app.services.pricing import PriceAggregatorService

router = APIRouter(prefix="/shopping-list", tags=["shopping-list"])


@router.get("", response_model=ShoppingListOut)
async def get_shopping_list(
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> ShoppingListOut:
    rows = (
        await db.execute(
            select(ShoppingListItem)
            .where(ShoppingListItem.telegram_user_id == tg_user.telegram_id)
            .options(selectinload(ShoppingListItem.ingredient))
            .order_by(ShoppingListItem.is_checked.asc(), ShoppingListItem.created_at.desc())
        )
    ).scalars().all()

    pricing = PriceAggregatorService()
    ings = [r.ingredient for r in rows if r.ingredient is not None]
    price_map = await pricing.ensure_prices_for_ingredients(db, ings)

    totals: dict[StoreChain, float] = {s: 0.0 for s in StoreChain}
    items_out: list[ShoppingListItemOut] = []

    for row in rows:
        item_prices: dict[StoreChain, StorePriceItemOut] = {}
        for store in StoreChain:
            sp = price_map.get((row.ingredient_id, store))
            if sp:
                prop = round((sp.price_per_100g_rub / 100.0) * row.weight_grams, 2)
                item_prices[store] = StorePriceItemOut(
                    store=store,
                    product_name=sp.product_name,
                    product_url=sp.product_url,
                    package_price_rub=sp.package_price_rub,
                    package_weight_g=sp.package_weight_g,
                    proportional_price_rub=prop,
                    is_promo=sp.is_promo,
                    is_fallback=sp.is_fallback,
                )
                if not row.is_checked:
                    totals[store] += prop

        items_out.append(
            ShoppingListItemOut(
                id=row.id,
                recipe_id=row.recipe_id,
                ingredient_id=row.ingredient_id,
                title=row.title,
                weight_grams=row.weight_grams,
                amount_display=row.amount_display,
                is_checked=row.is_checked,
                prices=item_prices,
                created_at=row.created_at,
            )
        )

    rounded_totals = {s: round(v, 2) for s, v in totals.items()}
    cheapest = min(rounded_totals, key=lambda s: rounded_totals[s])
    return ShoppingListOut(
        items=items_out,
        store_totals_rub=rounded_totals,
        cheapest_store=cheapest,
    )


@router.post("", response_model=ShoppingListOut)
async def add_to_shopping_list(
    payload: ShoppingListAddIn,
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> ShoppingListOut:
    for item in payload.items:
        ing_id = int(item["ingredient_id"])
        ing_exists = (
            await db.execute(select(Ingredient.id).where(Ingredient.id == ing_id))
        ).scalar_one_or_none()
        if not ing_exists:
            continue

        # Merge weight if unchecked item for same ingredient already exists
        existing = (
            await db.execute(
                select(ShoppingListItem).where(
                    ShoppingListItem.telegram_user_id == tg_user.telegram_id,
                    ShoppingListItem.ingredient_id == ing_id,
                    ShoppingListItem.is_checked.is_(False),
                )
            )
        ).scalar_one_or_none()

        grams = float(item.get("weight_grams") or 100.0)
        if existing:
            existing.weight_grams = round(existing.weight_grams + grams, 1)
            existing.amount_display = f"{int(existing.weight_grams)} г"
        else:
            db.add(
                ShoppingListItem(
                    telegram_user_id=tg_user.telegram_id,
                    recipe_id=payload.recipe_id,
                    ingredient_id=ing_id,
                    title=str(item.get("title") or "Продукт")[:255],
                    weight_grams=grams,
                    amount_display=item.get("amount_display") or f"{int(grams)} г",
                )
            )
    await db.commit()
    return await get_shopping_list(db=db, tg_user=tg_user)


@router.patch("/{item_id}/toggle", response_model=ShoppingListOut)
async def toggle_shopping_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> ShoppingListOut:
    row = (
        await db.execute(
            select(ShoppingListItem).where(
                ShoppingListItem.id == item_id,
                ShoppingListItem.telegram_user_id == tg_user.telegram_id,
            )
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")

    row.is_checked = not row.is_checked
    await db.commit()
    return await get_shopping_list(db=db, tg_user=tg_user)


@router.delete("/{item_id}", response_model=ShoppingListOut)
async def delete_shopping_item(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> ShoppingListOut:
    await db.execute(
        delete(ShoppingListItem).where(
            ShoppingListItem.id == item_id,
            ShoppingListItem.telegram_user_id == tg_user.telegram_id,
        )
    )
    await db.commit()
    return await get_shopping_list(db=db, tg_user=tg_user)


@router.delete("", response_model=ShoppingListOut)
async def clear_checked_items(
    db: AsyncSession = Depends(get_db),
    tg_user: TelegramUserContext = Depends(get_current_tg_user),
) -> ShoppingListOut:
    await db.execute(
        delete(ShoppingListItem).where(
            ShoppingListItem.telegram_user_id == tg_user.telegram_id,
            ShoppingListItem.is_checked.is_(True),
        )
    )
    await db.commit()
    return await get_shopping_list(db=db, tg_user=tg_user)
