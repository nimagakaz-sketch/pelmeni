from __future__ import annotations

import logging
import re

import httpx
from bs4 import BeautifulSoup

from app.services.scraper.base import (
    DEFAULT_HEADERS,
    BaseRecipeSourceAdapter,
    ParsedIngredient,
    ParsedStep,
    ScrapedRecipe,
    classify_meal_type,
    extract_airfryer_params,
)
from app.services.scraper.jsonld import parse_jsonld_recipe

logger = logging.getLogger(__name__)


class RussianFoodAdapter(BaseRecipeSourceAdapter):
    """Scraper adapter for russianfood.com Air Fryer recipes."""

    source_site = "russianfood.com"
    BASE_URL = "https://www.russianfood.com"
    LIST_URL = "https://www.russianfood.com/recipes/bytype/?fid=1162"

    async def fetch_recipes(
        self,
        client: httpx.AsyncClient,
        limit: int = 8,
    ) -> list[ScrapedRecipe]:
        links: list[str] = []
        try:
            resp = await client.get(self.LIST_URL, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "lxml")
            for a in soup.select("a[href*='/recipes/recipe.php?rid=']"):
                href = a.get("href") or ""
                if re.search(r"rid=\d+", href) and "аэрогрил" in a.get_text().lower():
                    full = self._make_absolute(self.BASE_URL, href.split("#")[0])
                    if full not in links:
                        links.append(full)
                if len(links) >= limit * 2:
                    break
        except Exception as exc:
            logger.warning("russianfood.com list fetch error: %s", exc)
            return []

        results: list[ScrapedRecipe] = []
        for url in links[: limit * 2]:
            if len(results) >= limit:
                break
            recipe = await self._parse_recipe_page(client, url)
            if recipe and recipe.ingredients and recipe.steps:
                results.append(recipe)
        return results

    async def _parse_recipe_page(self, client: httpx.AsyncClient, url: str) -> ScrapedRecipe | None:
        try:
            resp = await client.get(url, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
            resp.raise_for_status()
        except Exception as exc:
            logger.debug("russianfood.com page error (%s): %s", url, exc)
            return None

        recipe = parse_jsonld_recipe(resp.content, url, self.source_site)
        if recipe and recipe.ingredients and recipe.steps:
            return recipe

        soup = BeautifulSoup(resp.content, "lxml")
        h1 = soup.select_one("h1.title, h1")
        if not h1:
            return None
        title = self._clean_text(h1.get_text())

        ingredients: list[ParsedIngredient] = []
        for tr in soup.select(".ingr tr, .ingr li"):
            txt = self._clean_text(tr.get_text())
            if not txt or "продукты" in txt.lower():
                continue
            parts = re.split(r"\s*[—–\-]\s*", txt, maxsplit=1)
            if len(parts) == 2:
                ingredients.append(ParsedIngredient(name=parts[0].strip(), amount=parts[1].strip()))
            else:
                ingredients.append(ParsedIngredient(name=txt))

        steps: list[ParsedStep] = []
        for idx, div in enumerate(soup.select(".step_n p, .how p"), start=1):
            txt = self._clean_text(div.get_text())
            if txt:
                steps.append(ParsedStep(step=idx, text=txt))

        img = soup.select_one(".main_image img, .foto_big img")
        img_url = img.get("src") if img else None
        if img_url:
            img_url = self._make_absolute(self.BASE_URL, img_url)

        temp_c, time_min = extract_airfryer_params([title, *(s.text for s in steps)])
        return ScrapedRecipe(
            title=title,
            source_url=url,
            source_site=self.source_site,
            image_url=img_url,
            meal_type=classify_meal_type(title),
            airfryer_temp_c=temp_c,
            airfryer_time_min=time_min,
            servings=2,
            ingredients=ingredients,
            steps=steps,
        )
