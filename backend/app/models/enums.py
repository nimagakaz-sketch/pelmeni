from enum import Enum


class MealType(str, Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"


class StoreChain(str, Enum):
    MAGNIT = "magnit"
    PYATEROCHKA = "pyaterochka"
    LENTA = "lenta"


class NutritionSource(str, Enum):
    PARSED = "parsed"
    CALCULATED = "calculated"
    LLM = "llm"


class IngredientUnit(str, Enum):
    GRAM = "g"
    MILLILITER = "ml"
    PIECE = "pcs"
    TABLESPOON = "tbsp"
    TEASPOON = "tsp"
    TO_TASTE = "taste"
