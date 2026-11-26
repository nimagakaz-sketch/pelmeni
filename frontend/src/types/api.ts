export type MealType = 'breakfast' | 'lunch'
export type StoreChain = 'pyaterochka' | 'magnit' | 'lenta'

export const STORE_META: Record<
  StoreChain,
  { label: string; short: string; color: string; badgeBg: string }
> = {
  pyaterochka: {
    label: 'Пятёрочка',
    short: '5-ка',
    color: '#e52329',
    badgeBg: 'rgba(229, 35, 41, 0.16)',
  },
  magnit: {
    label: 'Магнит',
    short: 'Магнит',
    color: '#ff3b30',
    badgeBg: 'rgba(255, 59, 48, 0.16)',
  },
  lenta: {
    label: 'Лента',
    short: 'Лента',
    color: '#005bff',
    badgeBg: 'rgba(0, 91, 255, 0.16)',
  },
}

export interface StorePriceItem {
  store: StoreChain
  product_name: string
  product_url: string | null
  package_price_rub: number
  package_weight_g: number
  proportional_price_rub: number
  is_promo: boolean
  is_fallback: boolean
}

export interface RecipeIngredient {
  id: number
  ingredient_id: number
  name: string
  raw_name: string
  raw_amount: string | null
  weight_grams: number
  is_optional: boolean
  prices: Record<StoreChain, StorePriceItem>
}

export interface NutritionBlock {
  calories_per_100g: number
  protein_per_100g: number
  fat_per_100g: number
  carbs_per_100g: number
  calories_per_serving: number
  protein_per_serving: number
  fat_per_serving: number
  carbs_per_serving: number
  total_weight_g: number
  source: 'parsed' | 'calculated' | 'llm'
}

export interface RecipeStep {
  step: number
  text: string
  image_path?: string | null
}

export interface RecipeSummary {
  id: number
  title: string
  description: string | null
  image_path: string | null
  meal_type: MealType
  airfryer_temp_c: number | null
  airfryer_time_min: number | null
  servings: number
  calories_per_serving: number
  min_basket_price_rub: number
  cheapest_store: StoreChain
  store_totals_rub: Record<StoreChain, number>
  is_favorite: boolean
}

export interface RecipeDetail extends RecipeSummary {
  source_url: string
  source_site: string
  nutrition: NutritionBlock
  ingredients: RecipeIngredient[]
  steps: RecipeStep[]
}

export interface DailyMenu {
  menu_date: string
  breakfast: RecipeSummary[]
  lunch: RecipeSummary[]
}

export interface ShoppingListItem {
  id: number
  recipe_id: number | null
  ingredient_id: number
  title: string
  weight_grams: number
  amount_display: string | null
  is_checked: boolean
  prices: Record<StoreChain, StorePriceItem>
  created_at: string
}

export interface ShoppingListResponse {
  items: ShoppingListItem[]
  store_totals_rub: Record<StoreChain, number>
  cheapest_store: StoreChain
}

export interface UserSettings {
  telegram_id: number
  username: string | null
  first_name: string | null
  daily_digest_enabled: boolean
  preferred_store: StoreChain
}
