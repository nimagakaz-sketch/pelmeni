import { getInitData, getTelegramUser } from './telegram'
import type {
  DailyMenu,
  RecipeDetail,
  RecipeSummary,
  ShoppingListResponse,
  StoreChain,
  UserSettings,
} from '../types/api'

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1'

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers || {})
  headers.set('Content-Type', 'application/json')

  const initData = getInitData()
  if (initData) {
    headers.set('X-Telegram-Init-Data', initData)
  } else {
    const user = getTelegramUser()
    headers.set('X-Telegram-User-Id', String(user?.id || 991615028))
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new Error(`API ${res.status}: ${detail}`)
  }
  return res.json() as Promise<T>
}

export function resolveMediaUrl(path: string | null | undefined): string | null {
  if (!path) return null
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  // When VITE_API_BASE_URL is e.g. http://localhost:8000/api/v1, strip /api/v1 for /media
  if (API_BASE.startsWith('http')) {
    const origin = API_BASE.replace(/\/api\/v1\/?$/, '')
    return `${origin}${path}`
  }
  return path
}

export const api = {
  getTodayMenu: () => apiRequest<DailyMenu>('/menu/today'),
  getRecipeDetail: (id: number, servings?: number) =>
    apiRequest<RecipeDetail>(
      `/recipes/${id}${servings ? `?servings=${servings}` : ''}`,
    ),
  getFavorites: () => apiRequest<RecipeSummary[]>('/favorites'),
  toggleFavorite: (id: number) =>
    apiRequest<{ recipe_id: number; is_favorite: boolean }>(`/favorites/${id}`, {
      method: 'POST',
    }),
  getShoppingList: () => apiRequest<ShoppingListResponse>('/shopping-list'),
  addToShoppingList: (
    recipeId: number | null,
    items: Array<{
      ingredient_id: number
      title: string
      weight_grams: number
      amount_display: string | null
    }>,
  ) =>
    apiRequest<ShoppingListResponse>('/shopping-list', {
      method: 'POST',
      body: JSON.stringify({ recipe_id: recipeId, items }),
    }),
  toggleShoppingItem: (itemId: number) =>
    apiRequest<ShoppingListResponse>(`/shopping-list/${itemId}/toggle`, {
      method: 'PATCH',
    }),
  deleteShoppingItem: (itemId: number) =>
    apiRequest<ShoppingListResponse>(`/shopping-list/${itemId}`, {
      method: 'DELETE',
    }),
  clearCheckedShopping: () =>
    apiRequest<ShoppingListResponse>('/shopping-list', {
      method: 'DELETE',
    }),
  getMySettings: () => apiRequest<UserSettings>('/users/me'),
  updateMySettings: (payload: {
    daily_digest_enabled?: boolean
    preferred_store?: StoreChain
  }) =>
    apiRequest<UserSettings>('/users/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  triggerScrapeNow: (forceRefresh = false) =>
    apiRequest<{ breakfast: number; lunch: number; newly_scraped: number }>(
      `/admin/scrape-now?force_refresh=${forceRefresh}`,
      { method: 'POST' },
    ),
}
