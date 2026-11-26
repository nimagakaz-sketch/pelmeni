from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.models.enums import IngredientUnit, NutritionSource
from app.services.nutrition.nutrients_db import NutrientProfile, find_nutrient_profile


@dataclass
class NormalizedIngredientData:
    canonical_name: str
    category: str | None
    raw_name: str
    raw_amount: str | None
    amount_value: float | None
    unit: IngredientUnit
    weight_grams: float
    is_optional: bool
    kcal_per_100g: float
    protein_per_100g: float
    fat_per_100g: float
    carbs_per_100g: float
    avg_piece_weight_g: float


@dataclass
class NutritionSummary:
    total_weight_g: float
    calories_per_100g: float
    protein_per_100g: float
    fat_per_100g: float
    carbs_per_100g: float
    calories_per_serving: float
    protein_per_serving: float
    fat_per_serving: float
    carbs_per_serving: float
    source: NutritionSource


_UNIT_ALIASES: list[tuple[re.Pattern[str], IngredientUnit, float]] = [
    (re.compile(r"\b(?:кг|килограмм[а-я]*)\b", re.I), IngredientUnit.GRAM, 1000.0),
    (re.compile(r"\b(?:г|гр|грамм[а-я]*)\b", re.I), IngredientUnit.GRAM, 1.0),
    (re.compile(r"\b(?:л|литр[а-я]*)\b", re.I), IngredientUnit.MILLILITER, 1000.0),
    (re.compile(r"\b(?:мл|миллилитр[а-я]*)\b", re.I), IngredientUnit.MILLILITER, 1.0),
    (re.compile(r"\b(?:ст\.?\s*л\.?|столов[а-я]*\s+лож[а-я]*)\b", re.I), IngredientUnit.TABLESPOON, 15.0),
    (re.compile(r"\b(?:ч\.?\s*л\.?|чайн[а-я]*\s+лож[а-я]*)\b", re.I), IngredientUnit.TEASPOON, 5.0),
    (re.compile(r"\b(?:стакан[а-я]*|ст\.)\b", re.I), IngredientUnit.MILLILITER, 200.0),
    (re.compile(r"\b(?:шт\.?|штук[а-я]*|зубч[а-я]*|дольк[а-я]*|ломт[а-я]*|кусоч[а-я]*|пуч[а-я]*)\b", re.I), IngredientUnit.PIECE, 1.0),
    (re.compile(r"\b(?:по\s+вкусу|щепотк[а-я]*)\b", re.I), IngredientUnit.TO_TASTE, 0.0),
]


def _parse_number(text: str) -> float | None:
    """Parse integers, decimals, unicode fractions, and ranges like '1-2'."""
    text = text.strip().replace(",", ".")
    frac_map = {"½": "0.5", "¼": "0.25", "¾": "0.75", "⅓": "0.33", "⅔": "0.67"}
    for k, v in frac_map.items():
        text = text.replace(k, v)

    # Range: 100-150 -> average
    range_m = re.search(r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)", text)
    if range_m:
        return (float(range_m.group(1)) + float(range_m.group(2))) / 2.0

    # Slash fraction: 1/2
    slash_m = re.search(r"(\d+)\s*/\s*(\d+)", text)
    if slash_m and float(slash_m.group(2)) != 0:
        return float(slash_m.group(1)) / float(slash_m.group(2))

    num_m = re.search(r"(\d+(?:\.\d+)?)", text)
    if num_m:
        return float(num_m.group(1))
    return None


def clean_ingredient_name(raw_name: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", raw_name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.-—:")
    return cleaned.lower()


def normalize_ingredient(
    raw_name: str,
    raw_amount: str | None = None,
) -> NormalizedIngredientData:
    """Normalize raw Russian ingredient name & amount into canonical grams & macros."""
    cleaned_name = clean_ingredient_name(raw_name)
    profile: NutrientProfile | None = find_nutrient_profile(cleaned_name)

    canonical_name = profile.canonical_name if profile else (cleaned_name or raw_name.strip().lower())
    category = profile.category if profile else "прочее"
    avg_piece_g = profile.avg_piece_weight_g if profile else 100.0
    kcal = profile.kcal_per_100g if profile else 120.0
    prot = profile.protein_per_100g if profile else 5.0
    fat = profile.fat_per_100g if profile else 4.0
    carbs = profile.carbs_per_100g if profile else 14.0

    amount_str = (raw_amount or "").strip()
    amount_val = _parse_number(amount_str) if amount_str else None

    unit = IngredientUnit.GRAM
    multiplier = 1.0
    is_optional = False

    if not amount_str or "вкусу" in amount_str.lower() or "желанию" in amount_str.lower():
        unit = IngredientUnit.TO_TASTE
        multiplier = 0.0
        is_optional = "желанию" in amount_str.lower()
    else:
        for pattern, matched_unit, mult in _UNIT_ALIASES:
            if pattern.search(amount_str):
                unit = matched_unit
                multiplier = mult
                break
        else:
            if profile and profile.default_unit == IngredientUnit.PIECE:
                unit = IngredientUnit.PIECE

    if unit == IngredientUnit.TO_TASTE:
        weight_grams = 3.0 if canonical_name in {"соль", "паприка", "чеснок"} else 5.0
    elif unit == IngredientUnit.PIECE:
        count = amount_val if amount_val is not None else 1.0
        weight_grams = round(count * avg_piece_g, 1)
    elif unit in (IngredientUnit.TABLESPOON, IngredientUnit.TEASPOON):
        count = amount_val if amount_val is not None else 1.0
        weight_grams = round(count * multiplier, 1)
    elif unit in (IngredientUnit.GRAM, IngredientUnit.MILLILITER):
        val = amount_val if amount_val is not None else 100.0
        weight_grams = round(val * multiplier, 1)
    else:
        weight_grams = round(amount_val or 50.0, 1)

    return NormalizedIngredientData(
        canonical_name=canonical_name,
        category=category,
        raw_name=raw_name.strip(),
        raw_amount=raw_amount.strip() if raw_amount else None,
        amount_value=amount_val,
        unit=unit,
        weight_grams=max(weight_grams, 1.0),
        is_optional=is_optional,
        kcal_per_100g=kcal,
        protein_per_100g=prot,
        fat_per_100g=fat,
        carbs_per_100g=carbs,
        avg_piece_weight_g=avg_piece_g,
    )


def calculate_nutrition(
    ingredients: list[NormalizedIngredientData],
    servings: int = 2,
    parsed_per_100g: dict[str, float] | None = None,
) -> NutritionSummary:
    """Compute per-100g and per-serving KBJU using parsed values or ingredient sum."""
    safe_servings = max(servings, 1)
    total_weight = sum(item.weight_grams for item in ingredients)
    if total_weight <= 0:
        total_weight = 300.0

    if parsed_per_100g and parsed_per_100g.get("calories", 0) > 0:
        cal100 = float(parsed_per_100g["calories"])
        p100 = float(parsed_per_100g.get("protein", 0.0))
        f100 = float(parsed_per_100g.get("fat", 0.0))
        c100 = float(parsed_per_100g.get("carbs", 0.0))
        factor = total_weight / 100.0 / safe_servings
        return NutritionSummary(
            total_weight_g=round(total_weight, 1),
            calories_per_100g=round(cal100, 1),
            protein_per_100g=round(p100, 1),
            fat_per_100g=round(f100, 1),
            carbs_per_100g=round(c100, 1),
            calories_per_serving=round(cal100 * factor, 1),
            protein_per_serving=round(p100 * factor, 1),
            fat_per_serving=round(f100 * factor, 1),
            carbs_per_serving=round(c100 * factor, 1),
            source=NutritionSource.PARSED,
        )

    total_cal = sum(i.kcal_per_100g * i.weight_grams / 100.0 for i in ingredients)
    total_prot = sum(i.protein_per_100g * i.weight_grams / 100.0 for i in ingredients)
    total_fat = sum(i.fat_per_100g * i.weight_grams / 100.0 for i in ingredients)
    total_carbs = sum(i.carbs_per_100g * i.weight_grams / 100.0 for i in ingredients)

    scale_100 = 100.0 / total_weight
    return NutritionSummary(
        total_weight_g=round(total_weight, 1),
        calories_per_100g=round(total_cal * scale_100, 1),
        protein_per_100g=round(total_prot * scale_100, 1),
        fat_per_100g=round(total_fat * scale_100, 1),
        carbs_per_100g=round(total_carbs * scale_100, 1),
        calories_per_serving=round(total_cal / safe_servings, 1),
        protein_per_serving=round(total_prot / safe_servings, 1),
        fat_per_serving=round(total_fat / safe_servings, 1),
        carbs_per_serving=round(total_carbs / safe_servings, 1),
        source=NutritionSource.CALCULATED,
    )


async def estimate_nutrition_with_llm(
    title: str,
    ingredients_text: list[str],
    servings: int = 2,
) -> dict[str, float] | None:
    """Optional OpenAI-compatible LLM fallback to estimate KBJU per 100 g."""
    settings = get_settings()
    if not settings.llm_api_key:
        return None

    prompt = (
        "Оцени КБЖУ на 100 г готового блюда для аэрогриля.\n"
        f"Название: {title}\n"
        f"Порций: {servings}\n"
        f"Ингредиенты: {'; '.join(ingredients_text)}\n"
        'Верни строго JSON без пояснений: {"calories": число, "protein": число, "fat": число, "carbs": число}.'
    )
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "temperature": 0.1,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            match = re.search(r"\{.*\}", content, re.S)
            if not match:
                return None
            data = json.loads(match.group(0))
            return {
                "calories": float(data.get("calories", 0)),
                "protein": float(data.get("protein", 0)),
                "fat": float(data.get("fat", 0)),
                "carbs": float(data.get("carbs", 0)),
            }
    except Exception:
        return None
