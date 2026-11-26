from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.models.enums import StoreChain


@dataclass
class StoreProductMatch:
    store: StoreChain
    product_name: str
    package_price_rub: float
    package_weight_g: float
    product_url: str | None = None
    is_promo: bool = False
    is_fallback: bool = False

    @property
    def price_per_100g_rub(self) -> float:
        weight = max(self.package_weight_g, 1.0)
        return round((self.package_price_rub / weight) * 100.0, 2)


def parse_package_weight_grams(text: str, default_g: float = 500.0) -> float:
    """Extract package weight/volume in grams from a Russian retail SKU title."""
    lower = text.lower().replace(",", ".")

    # e.g. 1.5 кг, 500 г, 900 мл, 1 л
    m = re.search(r"(\d+(?:\.\d+)?)\s*(кг|г|гр|л|мл)\b", lower)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit in ("кг", "л"):
            return max(val * 1000.0, 10.0)
        return max(val, 10.0)

    # e.g. 10 шт (eggs)
    pcs = re.search(r"(\d+)\s*шт\b", lower)
    if pcs:
        count = int(pcs.group(1))
        if "яйц" in lower:
            return count * 55.0
        return count * 100.0

    return default_g


class BaseStoreAdapter(ABC):
    """Abstract interface for Russian retail store price lookup."""

    store: StoreChain

    @abstractmethod
    async def search_product(
        self,
        client: httpx.AsyncClient,
        query: str,
        city: str = "Москва",
    ) -> StoreProductMatch | None:
        """Search store catalog by normalized ingredient name."""
        raise NotImplementedError
