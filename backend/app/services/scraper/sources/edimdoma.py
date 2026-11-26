from __future__ import annotations

import logging
import re

import httpx
from bs4 import BeautifulSoup

from app.services.scraper.base import (
    DEFAULT_HEADERS,
    BaseRecipeSourceAdapter,
    ScrapedRecipe,
)
from app.services.scraper.jsonld import parse_jsonld_recipe

logger = logging.getLogger(__name__)


class EdimDomaAdapter(BaseRecipeSourceAdapter):
    """Scraper adapter for edimdoma.ru Air Fryer recipes (via JSON-LD)."""

    source_site = "edimdoma.ru"
    BASE_URL = "https://www.edimdoma.ru"
    SEARCH_URL = "https://www.edimdoma.ru/retsepty?keywords=%D0%B0%D1%8D%D1%80%D0%BE%D0%B3%D1%80%D0%B8%D0%BB%D1%8C"

    async def fetch_recipes(
        self,
        client: httpx.AsyncClient,
        limit: int = 8,
    ) -> list[ScrapedRecipe]:
        links: list[str] = []
        try:
            resp = await client.get(self.SEARCH_URL, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            for a in soup.select("a[href*='/retsepty/']"):
                href = a.get("href") or ""
                if re.search(r"/retsepty/\d+-", href):
                    full = self._make_absolute(self.BASE_URL, href.split("#")[0])
                    if full not in links:
                        links.append(full)
                if len(links) >= limit * 2:
                    break
        except Exception as exc:
            logger.warning("edimdoma.ru list fetch error: %s", exc)
            return []

        results: list[ScrapedRecipe] = []
        for url in links[: limit * 2]:
            if len(results) >= limit:
                break
            try:
                resp = await client.get(url, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
                resp.raise_for_status()
                recipe = parse_jsonld_recipe(resp.text, url, self.source_site)
                if recipe and recipe.ingredients and recipe.steps:
                    results.append(recipe)
            except Exception as exc:
                logger.debug("edimdoma.ru page error (%s): %s", url, exc)
        return results
