from __future__ import annotations

import logging
from typing import Any

import httpx

from app.models.enums import StoreChain
from app.services.pricing.base import (
    BaseStoreAdapter,
    StoreProductMatch,
    parse_package_weight_grams,
)

logger = logging.getLogger(__name__)

STORE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "ru-RU,ru;q=0.9",
}


class MagnitAdapter(BaseStoreAdapter):
    """Adapter for Magnit public catalog API (with graceful fallback on block)."""

    store = StoreChain.MAGNIT
    SEARCH_URL = "https://magnit.ru/api/v2/goods/search"

    async def search_product(
        self,
        client: httpx.AsyncClient,
        query: str,
        city: str = "Москва",
    ) -> StoreProductMatch | None:
        try:
            resp = await client.post(
                self.SEARCH_URL,
                headers={**STORE_HEADERS, "Content-Type": "application/json"},
                json={"term": query, "pagination": {"limit": 5, "offset": 0}},
                timeout=6.0,
            )
            if resp.status_code != 200:
                return None
            data: dict[str, Any] = resp.json()
            items = data.get("items") or data.get("goods") or []
            if not items:
                return None
            first = items[0]
            name = str(first.get("name") or query)
            raw_price = first.get("price") or first.get("offers", [{}])[0].get("price")
            if not raw_price:
                return None
            # Magnit often returns price in kopecks
            price_rub = float(raw_price) / 100.0 if float(raw_price) > 10000 else float(raw_price)
            weight_g = parse_package_weight_grams(name, default_g=400.0)
            return StoreProductMatch(
                store=self.store,
                product_name=name[:255],
                package_price_rub=round(price_rub, 2),
                package_weight_g=weight_g,
                product_url=f"https://magnit.ru/product/{first.get('code', '')}" if first.get("code") else None,
                is_promo=bool(first.get("isPromo") or first.get("discount")),
            )
        except Exception as exc:
            logger.debug("Magnit lookup skipped for '%s': %s", query, exc)
            return None


class PyaterochkaAdapter(BaseStoreAdapter):
    """Adapter for Pyaterochka (5ka.ru) public catalog API."""

    store = StoreChain.PYATEROCHKA
    SEARCH_URL = "https://5d.5ka.ru/api/catalog/v2/stores/31Z6/search"

    async def search_product(
        self,
        client: httpx.AsyncClient,
        query: str,
        city: str = "Москва",
    ) -> StoreProductMatch | None:
        try:
            resp = await client.get(
                self.SEARCH_URL,
                headers=STORE_HEADERS,
                params={"mode": "delivery", "q": query, "limit": 5},
                timeout=6.0,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            items = data.get("products") or []
            if not items:
                return None
            first = items[0]
            name = str(first.get("name") or query)
            prices = first.get("prices") or {}
            raw_price = prices.get("discount") or prices.get("regular")
            if not raw_price:
                return None
            price_rub = float(raw_price)
            weight_g = parse_package_weight_grams(name, default_g=400.0)
            plu = first.get("plu")
            return StoreProductMatch(
                store=self.store,
                product_name=name[:255],
                package_price_rub=round(price_rub, 2),
                package_weight_g=weight_g,
                product_url=f"https://5ka.ru/product/{plu}/" if plu else None,
                is_promo=bool(prices.get("discount")),
            )
        except Exception as exc:
            logger.debug("Pyaterochka lookup skipped for '%s': %s", query, exc)
            return None


class LentaAdapter(BaseStoreAdapter):
    """Adapter for Lenta public catalog API."""

    store = StoreChain.LENTA
    SEARCH_URL = "https://lenta.com/api-gateway/v1/catalog/items"

    async def search_product(
        self,
        client: httpx.AsyncClient,
        query: str,
        city: str = "Москва",
    ) -> StoreProductMatch | None:
        try:
            resp = await client.post(
                self.SEARCH_URL,
                headers={**STORE_HEADERS, "Content-Type": "application/json"},
                json={"query": query, "limit": 5, "offset": 0},
                timeout=6.0,
            )
            if resp.status_code != 200:
                return None
            data = resp.json()
            items = data.get("items") or []
            if not items:
                return None
            first = items[0]
            name = str(first.get("name") or query)
            prices = first.get("prices") or {}
            raw_price = prices.get("price") or prices.get("priceRegular")
            if not raw_price:
                return None
            price_rub = float(raw_price) / 100.0 if float(raw_price) > 10000 else float(raw_price)
            weight_g = parse_package_weight_grams(name, default_g=500.0)
            return StoreProductMatch(
                store=self.store,
                product_name=name[:255],
                package_price_rub=round(price_rub, 2),
                package_weight_g=weight_g,
                product_url=None,
                is_promo=bool(prices.get("isPromo")),
            )
        except Exception as exc:
            logger.debug("Lenta lookup skipped for '%s': %s", query, exc)
            return None
