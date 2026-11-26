from __future__ import annotations

import unittest

from app.models.enums import MealType, StoreChain
from app.services.nutrition import calculate_nutrition, normalize_ingredient
from app.services.pricing.fallback import get_fallback_store_price
from app.services.scraper.base import (
    classify_meal_type,
    extract_airfryer_params,
    normalize_title,
)


class CoreServicesTestCase(unittest.TestCase):
    def test_ingredient_normalization_and_kbju(self) -> None:
        ing1 = normalize_ingredient("Куриное филе", "300 г")
        ing2 = normalize_ingredient("Яйцо куриное", "2 шт")
        fish = normalize_ingredient("Скумбрия свежемороженая", "750 г")
        self.assertEqual(ing1.canonical_name, "куриное филе")
        self.assertEqual(ing1.weight_grams, 300.0)
        self.assertEqual(ing2.weight_grams, 110.0)
        self.assertEqual(fish.canonical_name, "лосось")

        summary = calculate_nutrition([ing1, ing2], servings=2)
        self.assertGreater(summary.calories_per_100g, 100)
        self.assertGreater(summary.calories_per_serving, 200)

    def test_airfryer_param_extraction_and_classification(self) -> None:
        temp, mins = extract_airfryer_params(
            ["Запекаем сырники в аэрогриле при 185°C ровно 14 минут"]
        )
        self.assertEqual(temp, 185)
        self.assertEqual(mins, 14)

        self.assertEqual(
            classify_meal_type("Творожные сырники на завтрак"),
            MealType.BREAKFAST,
        )
        self.assertEqual(
            classify_meal_type("Куриные крылышки с картофелем"),
            MealType.LUNCH,
        )
        self.assertEqual(
            normalize_title("Куриное филе в аэрогриле!"),
            "куриное филе",
        )

    def test_fallback_store_prices(self) -> None:
        p1 = get_fallback_store_price("куриное филе", StoreChain.PYATEROCHKA)
        p2 = get_fallback_store_price("куриное филе", StoreChain.MAGNIT)
        p3 = get_fallback_store_price("куриное филе", StoreChain.LENTA)
        self.assertTrue(p1.is_fallback)
        self.assertGreater(p1.package_price_rub, 50)
        self.assertGreater(p2.price_per_100g_rub, 10)
        self.assertGreater(p3.package_weight_g, 100)


if __name__ == "__main__":
    unittest.main()
