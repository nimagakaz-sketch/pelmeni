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


class PovarenokAdapter(BaseRecipeSourceAdapter):
    """Scraper adapter for povarenok.ru Air Fryer category."""

    source_site = "povarenok.ru"
    BASE_URL = "https://www.povarenok.ru"
    CATEGORY_URLS = (
        "https://www.povarenok.ru/recipes/category/227/",
        "https://www.povarenok.ru/recipes/category/227/~2/",
    )

    async def fetch_recipes(
        self,
        client: httpx.AsyncClient,
        limit: int = 8,
    ) -> list[ScrapedRecipe]:
        links: list[str] = []
        for cat_url in self.CATEGORY_URLS:
            try:
                resp = await client.get(cat_url, headers=DEFAULT_HEADERS, timeout=12.0, follow_redirects=True)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.content, "lxml")
                for a in soup.select("a[href*='/recipes/show/']"):
                    href = a.get("href") or ""
                    if re.search(r"/recipes/show/\d+", href):
                        full = self._make_absolute(self.BASE_URL, href.split("#")[0])
                        if full not in links:
                            links.append(full)
                    if len(links) >= limit * 2:
                        break
            except Exception as exc:
                logger.warning("povarenok.ru list fetch error (%s): %s", cat_url, exc)
            if len(links) >= limit * 2:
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
            logger.debug("povarenok.ru page error (%s): %s", url, exc)
            return None

        soup = BeautifulSoup(resp.content, "lxml")
        recipe = parse_jsonld_recipe(resp.content, url, self.source_site)
        if recipe and recipe.ingredients and recipe.steps:
            return recipe
        h1 = soup.select_one("h1")
        if not h1:
            return None
        title = self._clean_text(h1.get_text())

        ingredients: list[ParsedIngredient] = []
        for li in soup.select(".ingredients-bl li[itemprop='recipeIngredient'], .ingredients-bl li"):
            spans = li.select("span")
            if len(spans) >= 2:
                ingredients.append(
                    ParsedIngredient(
                        name=self._clean_text(spans[0].get_text()),
                        amount=self._clean_text(spans[-1].get_text()),
                    )
                )
            else:
                txt = self._clean_text(li.get_text())
                if txt:
                    ingredients.append(ParsedIngredient(name=txt))

        steps: list[ParsedStep] = []
        for idx, p in enumerate(soup.select(".cooking-bl p, [itemprop='recipeInstructions'] p"), start=1):
            txt = self._clean_text(p.get_text())
            if txt:
                steps.append(ParsedStep(step=idx, text=txt))

        img = soup.select_one(".m-img img[itemprop='image'], .m-img img")
        img_url = img.get("src") if img else None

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
