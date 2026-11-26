from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import IngredientUnit


@dataclass(frozen=True)
class NutrientProfile:
    canonical_name: str
    category: str
    kcal_per_100g: float
    protein_per_100g: float
    fat_per_100g: float
    carbs_per_100g: float
    avg_piece_weight_g: float = 100.0
    default_unit: IngredientUnit = IngredientUnit.GRAM
    aliases: tuple[str, ...] = ()


NUTRIENT_CATALOG: list[NutrientProfile] = [
    # Мясо и птица
    NutrientProfile(
        "куриное филе",
        "мясо и птица",
        113, 23.6, 1.9, 0.4,
        avg_piece_weight_g=220,
        aliases=("филе куриной грудки", "куриная грудка", "филе цыпленка", "грудка куриная"),
    ),
    NutrientProfile(
        "куриное бедро",
        "мясо и птица",
        185, 19.0, 12.0, 0.0,
        avg_piece_weight_g=160,
        aliases=("бедро куриное", "куриные бедра", "филе бедра курицы", "бедрышки"),
    ),
    NutrientProfile(
        "куриные крылья",
        "мясо и птица",
        215, 19.2, 15.0, 0.0,
        avg_piece_weight_g=85,
        aliases=("крылышки куриные", "крылья курицы", "крылышки"),
    ),
    NutrientProfile(
        "куриные голени",
        "мясо и птица",
        161, 19.5, 9.0, 0.0,
        avg_piece_weight_g=110,
        aliases=("голень куриная", "ножки куриные"),
    ),
    NutrientProfile(
        "филе индейки",
        "мясо и птица",
        114, 24.0, 1.5, 0.2,
        avg_piece_weight_g=200,
        aliases=("индейка", "грудка индейки", "бедро индейки"),
    ),
    NutrientProfile(
        "говядина",
        "мясо и птица",
        187, 18.9, 12.4, 0.0,
        avg_piece_weight_g=200,
        aliases=("вырезка говяжья", "стейк говяжий", "фарш говяжий"),
    ),
    NutrientProfile(
        "свинина",
        "мясо и птица",
        259, 16.0, 21.6, 0.0,
        avg_piece_weight_g=200,
        aliases=("свиная шея", "корейка свиная", "свиные ребрышки", "карбонад"),
    ),
    NutrientProfile(
        "фарш домашний",
        "мясо и птица",
        254, 17.2, 20.5, 0.0,
        aliases=("фарш", "фарш куриный", "фарш мясной", "фарш свино-говяжий"),
    ),
    NutrientProfile(
        "бекон",
        "мясо и птица",
        417, 13.0, 40.0, 0.5,
        avg_piece_weight_g=20,
        aliases=("грудинка", "бекон сырокопченый"),
    ),
    NutrientProfile(
        "ветчина",
        "мясо и птица",
        145, 17.5, 8.0, 1.2,
        avg_piece_weight_g=25,
        aliases=("колбаса", "сосиски", "сардельки"),
    ),
    # Рыба и морепродукты
    NutrientProfile(
        "лосось",
        "рыба",
        208, 20.4, 13.4, 0.0,
        avg_piece_weight_g=180,
        aliases=("семга", "форель", "красная рыба", "стейк лосося", "филе семги", "горбуша", "скумбрия"),
    ),
    NutrientProfile(
        "треска",
        "рыба",
        78, 17.5, 0.7, 0.0,
        avg_piece_weight_g=180,
        aliases=("минтай", "хек", "филе белой рыбы", "судак", "тиляпия"),
    ),
    NutrientProfile(
        "креветки",
        "рыба",
        95, 20.0, 1.4, 0.5,
        avg_piece_weight_g=15,
        aliases=("королевские креветки", "тигровые креветки"),
    ),
    # Яйца и молочные продукты
    NutrientProfile(
        "яйцо куриное",
        "яйца и молочные",
        157, 12.7, 11.5, 0.7,
        avg_piece_weight_g=55,
        default_unit=IngredientUnit.PIECE,
        aliases=("яйцо", "яйца", "куриные яйца", "яичный желток", "яичный белок"),
    ),
    NutrientProfile(
        "творог",
        "яйца и молочные",
        121, 17.2, 5.0, 1.8,
        aliases=("творог 5%", "творог 9%", "творог обезжиренный", "творог зерненый"),
    ),
    NutrientProfile(
        "сыр твердый",
        "яйца и молочные",
        350, 25.0, 27.0, 0.5,
        aliases=("сыр", "чеддер", "пармезан", "российский сыр", "гауда", "сыр тертый"),
    ),
    NutrientProfile(
        "моцарелла",
        "яйца и молочные",
        280, 22.0, 21.0, 2.2,
        avg_piece_weight_g=125,
        aliases=("сыр моцарелла", "сулугуни", "адыгейский сыр", "брынза"),
    ),
    NutrientProfile(
        "творожный сыр",
        "яйца и молочные",
        290, 6.5, 28.0, 3.0,
        aliases=("сливочный сыр", "крем-чиз", "рикотта"),
    ),
    NutrientProfile(
        "молоко",
        "яйца и молочные",
        54, 2.9, 2.5, 4.8,
        default_unit=IngredientUnit.MILLILITER,
        aliases=("молоко коровье", "сливки"),
    ),
    NutrientProfile(
        "сметана",
        "яйца и молочные",
        162, 2.8, 15.0, 3.6,
        aliases=("сметана 15%", "сметана 20%"),
    ),
    NutrientProfile(
        "йогурт греческий",
        "яйца и молочные",
        66, 8.0, 2.0, 4.0,
        aliases=("греческий йогурт", "йогурт натуральный", "кефир"),
    ),
    NutrientProfile(
        "масло сливочное",
        "масла и жиры",
        748, 0.5, 82.5, 0.8,
        aliases=("сливочное масло",),
    ),
    NutrientProfile(
        "масло растительное",
        "масла и жиры",
        884, 0.0, 99.9, 0.0,
        default_unit=IngredientUnit.MILLILITER,
        aliases=("масло оливковое", "масло подсолнечное", "оливковое масло", "подсолнечное масло"),
    ),
    # Овощи и грибы
    NutrientProfile(
        "картофель",
        "овощи",
        77, 2.0, 0.4, 16.3,
        avg_piece_weight_g=120,
        aliases=("картошка", "молодой картофель", "батат"),
    ),
    NutrientProfile(
        "кабачок",
        "овощи",
        24, 0.6, 0.3, 4.6,
        avg_piece_weight_g=250,
        aliases=("кабачки", "цукини"),
    ),
    NutrientProfile(
        "баклажан",
        "овощи",
        25, 1.2, 0.1, 4.5,
        avg_piece_weight_g=220,
        aliases=("баклажаны",),
    ),
    NutrientProfile(
        "брокколи",
        "овощи",
        34, 2.8, 0.4, 6.6,
        aliases=("капуста брокколи", "цветная капуста"),
    ),
    NutrientProfile(
        "перец болгарский",
        "овощи",
        27, 1.3, 0.1, 5.3,
        avg_piece_weight_g=150,
        aliases=("сладкий перец", "болгарский перец", "перец сладкий"),
    ),
    NutrientProfile(
        "помидоры",
        "овощи",
        20, 1.1, 0.2, 3.7,
        avg_piece_weight_g=110,
        aliases=("помидор", "томаты", "томаты черри", "черри"),
    ),
    NutrientProfile(
        "лук репчатый",
        "овощи",
        41, 1.4, 0.2, 8.2,
        avg_piece_weight_g=90,
        aliases=("лук", "репчатый лук", "лук красный", "зеленый лук"),
    ),
    NutrientProfile(
        "чеснок",
        "овощи",
        149, 6.5, 0.5, 29.9,
        avg_piece_weight_g=5,
        aliases=("зубчик чеснока", "сушеный чеснок", "чеснок гранулированный"),
    ),
    NutrientProfile(
        "морковь",
        "овощи",
        35, 1.3, 0.1, 6.9,
        avg_piece_weight_g=95,
        aliases=("морковка",),
    ),
    NutrientProfile(
        "шампиньоны",
        "овощи",
        27, 4.3, 1.0, 0.1,
        avg_piece_weight_g=25,
        aliases=("грибы", "шампиньоны свежие"),
    ),
    NutrientProfile(
        "шпинат",
        "овощи",
        23, 2.9, 0.4, 2.0,
        aliases=("зелень", "укроп", "петрушка", "руккола"),
    ),
    NutrientProfile(
        "авокадо",
        "овощи",
        160, 2.0, 14.7, 1.8,
        avg_piece_weight_g=150,
        aliases=(),
    ),
    # Крупы, мука, выпечка
    NutrientProfile(
        "овсяные хлопья",
        "крупы и мука",
        366, 12.3, 6.1, 61.8,
        aliases=("геркулес", "овсянка", "овсяная мука"),
    ),
    NutrientProfile(
        "мука пшеничная",
        "крупы и мука",
        342, 10.3, 1.1, 70.6,
        aliases=("мука", "рисовая мука", "кукурузный крахмал", "крахмал"),
    ),
    NutrientProfile(
        "панировочные сухари",
        "крупы и мука",
        347, 10.5, 2.1, 71.0,
        aliases=("сухари панировочные", "сухари панко"),
    ),
    NutrientProfile(
        "хлеб для тостов",
        "выпечка",
        265, 8.5, 3.2, 49.0,
        avg_piece_weight_g=35,
        default_unit=IngredientUnit.PIECE,
        aliases=("хлеб", "тостовый хлеб", "батон", "багет", "булочка"),
    ),
    NutrientProfile(
        "лаваш",
        "выпечка",
        277, 8.1, 1.0, 56.0,
        avg_piece_weight_g=100,
        aliases=("лаваш тонкий", "тортилья", "лепешка"),
    ),
    NutrientProfile(
        "слоеное тесто",
        "выпечка",
        355, 6.2, 20.5, 36.4,
        aliases=("тесто слоеное", "тесто слоеное бездрожжевое"),
    ),
    # Фрукты и сладкое
    NutrientProfile(
        "банан",
        "фрукты",
        89, 1.1, 0.3, 22.8,
        avg_piece_weight_g=120,
        aliases=("бананы",),
    ),
    NutrientProfile(
        "яблоко",
        "фрукты",
        52, 0.3, 0.2, 13.8,
        avg_piece_weight_g=160,
        aliases=("яблоки", "груша"),
    ),
    NutrientProfile(
        "ягоды",
        "фрукты",
        45, 0.9, 0.3, 9.5,
        aliases=("черника", "малина", "клубника", "вишня"),
    ),
    NutrientProfile(
        "мед",
        "сладости и соусы",
        304, 0.3, 0.0, 82.4,
        aliases=("мёд",),
    ),
    NutrientProfile(
        "сахар",
        "сладости и соусы",
        398, 0.0, 0.0, 99.8,
        aliases=("сахарный песок", "сахарозаменитель", "эритрит"),
    ),
    # Соусы и специи
    NutrientProfile(
        "соевый соус",
        "сладости и соусы",
        53, 8.1, 0.0, 4.9,
        default_unit=IngredientUnit.MILLILITER,
        aliases=("терияки", "соус терияки"),
    ),
    NutrientProfile(
        "томатная паста",
        "сладости и соусы",
        82, 4.3, 0.5, 18.9,
        aliases=("кетчуп", "томатный соус"),
    ),
    NutrientProfile(
        "горчица",
        "сладости и соусы",
        162, 5.7, 6.4, 22.0,
        aliases=("дижонская горчица", "майонез"),
    ),
    NutrientProfile(
        "паприка",
        "специи",
        282, 14.1, 12.9, 34.0,
        aliases=("копченая паприка", "специи", "приправа", "итальянские травы", "куркума", "корица"),
    ),
    NutrientProfile(
        "соль",
        "специи",
        0, 0.0, 0.0, 0.0,
        aliases=("перец черный", "перец молотый", "соль и перец"),
    ),
    NutrientProfile(
        "лимон",
        "фрукты",
        29, 1.1, 0.3, 9.3,
        avg_piece_weight_g=100,
        aliases=("сок лимона", "лимонный сок"),
    ),
]


def find_nutrient_profile(raw_name: str) -> NutrientProfile | None:
    """Match a raw Russian ingredient name to a canonical NutrientProfile."""
    cleaned = raw_name.lower().strip()
    if not cleaned:
        return None

    # Exact canonical or alias match
    for profile in NUTRIENT_CATALOG:
        if cleaned == profile.canonical_name:
            return profile
        if cleaned in profile.aliases:
            return profile

    # Substring match (prefer longest matching token, require >= 3 chars)
    best_match: tuple[int, NutrientProfile] | None = None
    for profile in NUTRIENT_CATALOG:
        candidates = (profile.canonical_name, *profile.aliases)
        for token in candidates:
            if len(token) < 3:
                continue
            if token in cleaned or (len(cleaned) >= 4 and cleaned in token):
                score = len(token)
                if best_match is None or score > best_match[0]:
                    best_match = (score, profile)

    if best_match:
        return best_match[1]

    # Simple stem fallback on first significant word
    words = [w for w in cleaned.replace(",", " ").split() if len(w) >= 4]
    for word in words:
        stem = word[: max(4, len(word) - 2)]
        for profile in NUTRIENT_CATALOG:
            if stem in profile.canonical_name or any(stem in a for a in profile.aliases):
                return profile
    return None
