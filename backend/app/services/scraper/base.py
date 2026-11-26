from __future__ import annotations

import hashlib
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

from app.core.config import get_settings
from app.models.enums import MealType

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
}

BREAKFAST_KEYWORDS = (
    "завтрак",
    "омлет",
    "сырник",
    "запеканк",
    "яичниц",
    "тост",
    "сэндвич",
    "бутерброд",
    "гренк",
    "каша",
    "овсян",
    "гранол",
    "творож",
    "блин",
    "оладь",
    "шакшук",
    "яйц",
    "круассан",
    "слойк",
    "панкейк",
)

LUNCH_KEYWORDS = (
    "обед",
    "ужин",
    "куриц",
    "курин",
    "крылышк",
    "бедр",
    "голен",
    "филе",
    "индейк",
    "свинин",
    "говядин",
    "стейк",
    "котлет",
    "рыб",
    "лосос",
    "семг",
    "треск",
    "кревет",
    "картоф",
    "фри",
    "по-деревенски",
    "мяс",
    "фарш",
    "шашлык",
    "кабач",
    "баклажан",
    "овощ",
    "шампиньон",
    "наггетс",
)


@dataclass
class ParsedIngredient:
    name: str
    amount: str | None = None


@dataclass
class ParsedStep:
    step: int
    text: str
    image_url: str | None = None


@dataclass
class ScrapedRecipe:
    title: str
    source_url: str
    source_site: str
    description: str | None = None
    image_url: str | None = None
    meal_type: MealType | None = None
    airfryer_temp_c: int | None = None
    airfryer_time_min: int | None = None
    servings: int = 2
    ingredients: list[ParsedIngredient] = field(default_factory=list)
    steps: list[ParsedStep] = field(default_factory=list)
    parsed_kbju_per_100g: dict[str, float] | None = None


def normalize_title(title: str) -> str:
    """Normalize recipe title for 30-day deduplication."""
    text = title.lower().strip()
    text = text.replace("ё", "е")
    text = re.sub(r"[^a-zа-я0-9\s]", " ", text)
    text = re.sub(r"\b(?:в\s+аэрогриле|для\s+аэрогриля|аэрогриль)\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def classify_meal_type(title: str, description: str = "", category_hint: str = "") -> MealType:
    """Classify a recipe into breakfast or lunch using Russian culinary heuristics."""
    haystack = f"{title} {description} {category_hint}".lower().replace("ё", "е")
    b_score = sum(2 if kw in title.lower() else 1 for kw in BREAKFAST_KEYWORDS if kw in haystack)
    l_score = sum(2 if kw in title.lower() else 1 for kw in LUNCH_KEYWORDS if kw in haystack)

    if b_score > l_score:
        return MealType.BREAKFAST
    return MealType.LUNCH


def extract_airfryer_params(texts: list[str]) -> tuple[int, int]:
    """Extract temperature (C) and cooking time (min) from recipe text with sane defaults."""
    joined = " ".join(t for t in texts if t).lower()

    temp: int | None = None
    temp_matches = re.findall(r"(?<!\d)(1[2-9]0|2[0-3]0|1[4-9]\d|2[0-2]\d)\s*(?:°\s*[cс]?|градус[а-я]*)", joined)
    for m in temp_matches:
        val = int(m)
        if 120 <= val <= 230:
            temp = val
            break

    minutes: int | None = None
    time_matches = re.findall(r"(?<!\d)(\d{1,2})\s*(?:-\s*(\d{1,2})\s*)?(?:мин(?:ут[а-я]*)?\.?)\b", joined)
    for m1, m2 in time_matches:
        val = int(m2 or m1)
        if 3 <= val <= 90:
            minutes = val
            break

    return temp or 180, minutes or 15


def parse_iso_duration_minutes(duration: str | None) -> int | None:
    """Parse ISO-8601 duration like PT25M or PT1H15M into minutes."""
    if not duration:
        return None
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", duration.strip(), re.I)
    if not m:
        return None
    hours = int(m.group(1) or 0)
    mins = int(m.group(2) or 0)
    total = hours * 60 + mins
    return total if total > 0 else None


async def download_recipe_image(
    client: httpx.AsyncClient,
    image_url: str | None,
    recipe_key: str,
    title: str,
) -> str | None:
    """Download external image locally to MEDIA_DIR/recipes/ to prevent hotlink failures."""
    settings = get_settings()
    recipes_dir = Path(settings.media_dir) / "recipes"
    recipes_dir.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256(recipe_key.encode("utf-8")).hexdigest()[:16]
    dest_path = recipes_dir / f"{digest}.jpg"
    public_url = f"{settings.media_base_url.rstrip('/')}/recipes/{digest}.jpg"

    if dest_path.exists() and dest_path.stat().st_size > 1024:
        return public_url

    if image_url and image_url.startswith(("http://", "https://")):
        try:
            resp = await client.get(
                image_url,
                headers={**DEFAULT_HEADERS, "Referer": image_url},
                follow_redirects=True,
                timeout=15.0,
            )
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if "image" in content_type and len(resp.content) > 1024:
                dest_path.write_bytes(resp.content)
                return public_url
        except Exception as exc:
            logger.debug("Image download failed for %s: %s", image_url, exc)

    # Generate clean local placeholder card so UI never shows broken images
    generate_fallback_card_image(dest_path, title)
    return public_url


def generate_fallback_card_image(dest_path: Path, title: str) -> None:
    """Render a clean gradient food card image locally if external download failed."""
    width, height = 800, 540
    img = Image.new("RGB", (width, height), "#1c1c1e")
    draw = ImageDraw.Draw(img)

    # Warm culinary gradient stripes
    for y in range(height):
        t = y / height
        r = int(42 + 135 * (1 - t))
        g = int(28 + 68 * (1 - t))
        b = int(38 + 45 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Subtle glowing plate circle
    draw.ellipse([240, 110, 560, 430], fill=(255, 145, 77), outline=(255, 200, 140), width=4)
    draw.ellipse([268, 138, 532, 402], fill=(35, 30, 34))

    font = ImageFont.load_default()
    short_title = (title[:44] + "…") if len(title) > 45 else title
    draw.text((40, height - 70), short_title, fill=(255, 255, 255), font=font)
    img.save(dest_path, format="JPEG", quality=88)


class BaseRecipeSourceAdapter(ABC):
    """Abstract culinary portal adapter for Air Fryer recipes."""

    source_site: str

    @abstractmethod
    async def fetch_recipes(
        self,
        client: httpx.AsyncClient,
        limit: int = 10,
    ) -> list[ScrapedRecipe]:
        """Search and parse fresh Air Fryer recipes from this donor site."""
        raise NotImplementedError

    def _make_absolute(self, base: str, href: str) -> str:
        if href.startswith("http"):
            return href
        if href.startswith("//"):
            return "https:" + href
        return base.rstrip("/") + "/" + href.lstrip("/")

    def _clean_text(self, value: Any) -> str:
        if value is None:
            return ""
        return re.sub(r"\s+", " ", str(value)).strip()
