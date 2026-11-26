from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup

from app.services.scraper.base import (
    ParsedIngredient,
    ParsedStep,
    ScrapedRecipe,
    classify_meal_type,
    extract_airfryer_params,
    parse_iso_duration_minutes,
)


def _iter_jsonld_nodes(data: Any) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    if isinstance(data, dict):
        if "@graph" in data and isinstance(data["@graph"], list):
            for item in data["@graph"]:
                nodes.extend(_iter_jsonld_nodes(item))
        else:
            nodes.append(data)
    elif isinstance(data, list):
        for item in data:
            nodes.extend(_iter_jsonld_nodes(item))
    return nodes


def _extract_number(val: Any) -> float | None:
    if val is None:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)", str(val))
    return float(m.group(1).replace(",", ".")) if m else None


def _split_ingredient_line(line: str) -> ParsedIngredient:
    cleaned = re.sub(r"\s+", " ", line).strip()
    # Common patterns: "Куриное филе - 300 г", "Яйцо: 2 шт"
    m = re.match(r"^(.+?)\s*[—–\-:]\s*(\d+.*|по вкусу.*)$", cleaned, re.I)
    if m:
        return ParsedIngredient(name=m.group(1).strip(), amount=m.group(2).strip())
    return ParsedIngredient(name=cleaned, amount=None)


def parse_jsonld_recipe(
    html: str | bytes,
    url: str,
    source_site: str,
) -> ScrapedRecipe | None:
    """Extract a Recipe from Schema.org JSON-LD blocks if present on the page."""
    soup = BeautifulSoup(html, "lxml")
    recipe_node: dict[str, Any] | None = None

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except Exception:
            continue
        for node in _iter_jsonld_nodes(parsed):
            node_type = node.get("@type")
            types = node_type if isinstance(node_type, list) else [node_type]
            if any(str(t).lower() == "recipe" for t in types if t):
                recipe_node = node
                break
        if recipe_node:
            break

    if not recipe_node:
        return None

    title = str(recipe_node.get("name") or "").strip()
    if not title:
        return None

    description = str(recipe_node.get("description") or "").strip() or None

    # Image extraction
    image_val = recipe_node.get("image")
    image_url: str | None = None
    if isinstance(image_val, str):
        image_url = image_val
    elif isinstance(image_val, list) and image_val:
        first = image_val[0]
        image_url = first.get("url") if isinstance(first, dict) else str(first)
    elif isinstance(image_val, dict):
        image_url = image_val.get("url")

    # Ingredients
    raw_ingredients = recipe_node.get("recipeIngredient") or []
    ingredients = [
        _split_ingredient_line(str(item))
        for item in raw_ingredients
        if str(item).strip()
    ]

    # Steps
    steps: list[ParsedStep] = []
    raw_instructions = recipe_node.get("recipeInstructions") or []
    if isinstance(raw_instructions, str):
        parts = [p.strip() for p in re.split(r"\n+", raw_instructions) if p.strip()]
        steps = [ParsedStep(step=idx + 1, text=part) for idx, part in enumerate(parts)]
    elif isinstance(raw_instructions, list):
        idx = 1
        for item in raw_instructions:
            if isinstance(item, str) and item.strip():
                steps.append(ParsedStep(step=idx, text=item.strip()))
                idx += 1
            elif isinstance(item, dict):
                if item.get("@type") == "HowToSection" and isinstance(item.get("itemListElement"), list):
                    for sub in item["itemListElement"]:
                        txt = str(sub.get("text") or sub.get("name") or "").strip()
                        if txt:
                            steps.append(ParsedStep(step=idx, text=txt))
                            idx += 1
                else:
                    txt = str(item.get("text") or item.get("name") or "").strip()
                    if txt:
                        steps.append(ParsedStep(step=idx, text=txt))
                        idx += 1

    # Servings
    servings_val = _extract_number(recipe_node.get("recipeYield"))
    servings = int(servings_val) if servings_val and 1 <= servings_val <= 16 else 2

    # Nutrition
    parsed_kbju: dict[str, float] | None = None
    nut = recipe_node.get("nutrition")
    if isinstance(nut, dict):
        cal = _extract_number(nut.get("calories"))
        if cal and cal > 0:
            parsed_kbju = {
                "calories": cal,
                "protein": _extract_number(nut.get("proteinContent")) or 0.0,
                "fat": _extract_number(nut.get("fatContent")) or 0.0,
                "carbs": _extract_number(nut.get("carbohydrateContent")) or 0.0,
            }

    text_corpus = [title, description or "", *(s.text for s in steps)]
    temp_c, time_min = extract_airfryer_params(text_corpus)
    iso_cook = parse_iso_duration_minutes(recipe_node.get("cookTime") or recipe_node.get("totalTime"))
    if iso_cook and 3 <= iso_cook <= 90:
        time_min = iso_cook

    cat_hint = str(recipe_node.get("recipeCategory") or "")
    meal_type = classify_meal_type(title, description or "", cat_hint)

    return ScrapedRecipe(
        title=title,
        source_url=url,
        source_site=source_site,
        description=description,
        image_url=image_url,
        meal_type=meal_type,
        airfryer_temp_c=temp_c,
        airfryer_time_min=time_min,
        servings=servings,
        ingredients=ingredients,
        steps=steps,
        parsed_kbju_per_100g=parsed_kbju,
    )
