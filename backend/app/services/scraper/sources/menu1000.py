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


class Menu1000Adapter(BaseRecipeSourceAdapter):
    """Scraper adapter for 1000.menu Air Fryer catalog."""

    source_site = "1000.menu"
    BASE_URL = "https://1000.menu"
    LIST_URLS = (
        "https://1000.menu/cooking/v-aerogrile",
        "https://1000.menu/search?q=%D0%B0%D1%8D%D1%80%D0%BE%D0%B3%D1%80%D0%B8%D0%BB%D1%8C",
    )

    async def fetch_recipes(
        self,
        client: httpx.AsyncClient,
        limit: int = 8,
    ) -> list[ScrapedRecipe]:
        links: list[str] = []
        for list_url in self.LIST_URLS:
            try:
                resp = await client.get(list_url, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, "lxml")
                for a in soup.select("a[href*='/cooking/']"):
                    href = a.get("href") or ""
                    if re.search(r"/cooking/\d+-", href):
                        full = self._make_absolute(self.BASE_URL, href.split("#")[0])
                        if full not in links:
                            links.append(full)
                    if len(links) >= limit * 2:
                        break
            except Exception as exc:
                logger.warning("1000.menu list fetch error (%s): %s", list_url, exc)
            if len(links) >= limit:
                break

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
            logger.debug("1000.menu page error (%s): %s", url, exc)
            return None

        html = resp.text
        recipe = parse_jsonld_recipe(html, url, self.source_site)
        if recipe and recipe.ingredients and recipe.steps:
            return recipe

        soup = BeautifulSoup(html, "lxml")
        h1 = soup.select_one("h1")
        if not h1:
            return None
        title = self._clean_text(h1.get_text())

        ingredients: list[ParsedIngredient] = []
        for row in soup.select(".ingredient, [itemprop='recipeIngredient']"):
            name_el = row.select_one(".name, a")
            qty_el = row.select_one(".value, .count")
            if name_el:
                ingredients.append(
                    ParsedIngredient(
                        name=self._clean_text(name_el.get_text()),
                        amount=self._clean_text(qty_el.get_text()) if qty_el else None,
                    )
                )

        steps: list[ParsedStep] = []
        for idx, st in enumerate(soup.select(".instruction, [itemprop='recipeInstructions'] li"), start=1):
            txt = self._clean_text(st.get_text())
            if txt:
                steps.append(ParsedStep(step=idx, text=txt))

        img = soup.select_one(".main-photo img, [itemprop='image']")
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
