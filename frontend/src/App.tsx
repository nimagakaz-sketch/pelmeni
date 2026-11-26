import { useCallback, useEffect, useState } from 'react'
import { Settings, Sparkles, Sun, Utensils } from 'lucide-react'
import { LiquidGlassTabBar, type TabKey } from './components/LiquidGlassTabBar'
import { RecipeCard } from './components/RecipeCard'
import { RecipeDetailSheet } from './components/RecipeDetailSheet'
import { SettingsModal } from './components/SettingsModal'
import { ShoppingListView } from './components/ShoppingListView'
import { api } from './lib/api'
import {
  getTelegramUser,
  hapticImpact,
  hapticSelection,
  initTelegramWebApp,
} from './lib/telegram'
import type {
  DailyMenu,
  MealType,
  RecipeSummary,
  ShoppingListResponse,
  StoreChain,
  UserSettings,
} from './types/api'

function formatRussianDate(isoDate?: string): string {
  const date = isoDate ? new Date(`${isoDate}T00:00:00`) : new Date()
  return date.toLocaleDateString('ru-RU', {
    day: 'numeric',
    month: 'long',
    weekday: 'short',
  })
}

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('menu')
  const [mealFilter, setMealFilter] = useState<MealType>('breakfast')
  const [menu, setMenu] = useState<DailyMenu | null>(null)
  const [favorites, setFavorites] = useState<RecipeSummary[]>([])
  const [shopping, setShopping] = useState<ShoppingListResponse | null>(null)
  const [settings, setSettings] = useState<UserSettings | null>(null)
  const [selectedStore, setSelectedStore] = useState<StoreChain>('pyaterochka')
  const [openRecipeId, setOpenRecipeId] = useState<number | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const tgUser = getTelegramUser()

  const loadAllData = useCallback(async () => {
    setError(null)
    try {
      const [menuRes, favRes, shopRes, userRes] = await Promise.all([
        api.getTodayMenu(),
        api.getFavorites(),
        api.getShoppingList(),
        api.getMySettings(),
      ])
      setMenu(menuRes)
      setFavorites(favRes)
      setShopping(shopRes)
      setSettings(userRes)
      setSelectedStore(userRes.preferred_store)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Не удалось загрузить данные. Проверьте подключение к API.',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const { cleanup } = initTelegramWebApp()
    void loadAllData()
    return cleanup
  }, [loadAllData])

  const handleToggleFavorite = async (recipeId: number) => {
    const res = await api.toggleFavorite(recipeId)
    setMenu((prev) => {
      if (!prev) return prev
      const patch = (arr: RecipeSummary[]) =>
        arr.map((r) =>
          r.id === recipeId ? { ...r, is_favorite: res.is_favorite } : r,
        )
      return {
        ...prev,
        breakfast: patch(prev.breakfast),
        lunch: patch(prev.lunch),
      }
    })
    const favRes = await api.getFavorites()
    setFavorites(favRes)
  }

  const handleToggleShoppingItem = async (id: number) => {
    const next = await api.toggleShoppingItem(id)
    setShopping(next)
  }

  const handleDeleteShoppingItem = async (id: number) => {
    const next = await api.deleteShoppingItem(id)
    setShopping(next)
  }

  const handleClearCheckedShopping = async () => {
    const next = await api.clearCheckedShopping()
    setShopping(next)
  }

  const activeRecipes =
    mealFilter === 'breakfast' ? menu?.breakfast || [] : menu?.lunch || []

  const uncheckedShoppingCount =
    shopping?.items.filter((i) => !i.is_checked).length || 0

  return (
    <div className="min-h-screen bg-[var(--tg-bg)] text-[var(--tg-text)] pb-28">
      {/* Ambient top glow matching iOS Liquid Glass aesthetic */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-x-0 top-0 h-56 opacity-45"
        style={{
          background:
            'radial-gradient(circle at 20% 0%, rgba(255, 138, 92, 0.35), transparent 55%), radial-gradient(circle at 85% 10%, rgba(58, 139, 247, 0.35), transparent 55%)',
        }}
      />

      <div className="relative mx-auto max-w-xl px-4 pt-4">
        {/* Header */}
        <header className="mb-4 flex items-center justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-[var(--tg-hint)]">
              <Sparkles className="h-3.5 w-3.5 text-orange-400" />
              <span>{formatRussianDate(menu?.menu_date)}</span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight">
              Аэрогриль Меню
            </h1>
          </div>

          <button
            type="button"
            onClick={() => {
              hapticImpact('light')
              setShowSettings(true)
            }}
            className="flex items-center gap-2 rounded-full bg-[var(--tg-secondary-bg)] px-3 py-1.5 border border-white/10 active:scale-95"
          >
            <span className="grid h-7 w-7 place-items-center rounded-full bg-gradient-to-br from-orange-400 to-blue-500 text-xs font-bold text-white">
              {(tgUser?.first_name || settings?.first_name || 'Ш')[0]}
            </span>
            <Settings className="h-4 w-4 text-[var(--tg-hint)]" />
          </button>
        </header>

        {error && (
          <div className="mb-4 rounded-2xl bg-rose-500/15 p-3 text-xs text-rose-300 border border-rose-500/30">
            {error}
          </div>
        )}

        {loading ? (
          <div className="space-y-4">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-60 animate-pulse rounded-[26px] bg-[var(--tg-secondary-bg)]"
              />
            ))}
          </div>
        ) : (
          <>
            {activeTab === 'menu' && (
              <section className="space-y-4">
                {/* Завтрак / Обед segmented switch */}
                <div className="grid grid-cols-2 gap-1.5 rounded-full bg-[var(--tg-secondary-bg)] p-1.5 border border-white/10">
                  <button
                    type="button"
                    onClick={() => {
                      hapticSelection()
                      setMealFilter('breakfast')
                    }}
                    className={`flex items-center justify-center gap-2 rounded-full py-2.5 text-sm font-semibold transition-all ${
                      mealFilter === 'breakfast'
                        ? 'bg-[var(--tg-accent)] text-[var(--tg-accent-text)] shadow'
                        : 'text-[var(--tg-hint)]'
                    }`}
                  >
                    <Sun className="h-4 w-4" />
                    <span>Завтрак ({menu?.breakfast.length || 0})</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      hapticSelection()
                      setMealFilter('lunch')
                    }}
                    className={`flex items-center justify-center gap-2 rounded-full py-2.5 text-sm font-semibold transition-all ${
                      mealFilter === 'lunch'
                        ? 'bg-[var(--tg-accent)] text-[var(--tg-accent-text)] shadow'
                        : 'text-[var(--tg-hint)]'
                    }`}
                  >
                    <Utensils className="h-4 w-4" />
                    <span>Обед ({menu?.lunch.length || 0})</span>
                  </button>
                </div>

                <div className="space-y-4">
                  {activeRecipes.map((recipe) => (
                    <RecipeCard
                      key={recipe.id}
                      recipe={recipe}
                      onOpen={setOpenRecipeId}
                      onToggleFavorite={handleToggleFavorite}
                    />
                  ))}
                </div>
              </section>
            )}

            {activeTab === 'favorites' && (
              <section className="space-y-4">
                <div>
                  <h2 className="text-xl font-bold">Избранные рецепты</h2>
                  <p className="text-xs text-[var(--tg-hint)]">
                    Сохранённые блюда остаются у вас навсегда
                  </p>
                </div>

                {favorites.length === 0 ? (
                  <div className="rounded-[26px] bg-[var(--tg-secondary-bg)] p-8 text-center border border-white/10">
                    <div className="text-3xl mb-2">❤️</div>
                    <div className="font-semibold mb-1">Пока пусто</div>
                    <p className="text-xs text-[var(--tg-hint)]">
                      Нажмите на сердечко в карточке блюда дня, чтобы сохранить
                      понравившийся рецепт.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {favorites.map((recipe) => (
                      <RecipeCard
                        key={recipe.id}
                        recipe={recipe}
                        onOpen={setOpenRecipeId}
                        onToggleFavorite={handleToggleFavorite}
                      />
                    ))}
                  </div>
                )}
              </section>
            )}

            {activeTab === 'shopping' && (
              <ShoppingListView
                data={shopping}
                selectedStore={selectedStore}
                onSelectStore={setSelectedStore}
                onToggleItem={handleToggleShoppingItem}
                onDeleteItem={handleDeleteShoppingItem}
                onClearChecked={handleClearCheckedShopping}
                onRefresh={() => void loadAllData()}
              />
            )}
          </>
        )}
      </div>

      {/* Liquid Glass Tab Bar from liquid-glass-kit */}
      <LiquidGlassTabBar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        favoritesCount={favorites.length}
        shoppingCount={uncheckedShoppingCount}
      />

      {/* Recipe detail modal */}
      {openRecipeId !== null && (
        <RecipeDetailSheet
          recipeId={openRecipeId}
          preferredStore={selectedStore}
          onClose={() => setOpenRecipeId(null)}
          onToggleFavorite={handleToggleFavorite}
          onAddedToShopping={() => {
            void api.getShoppingList().then(setShopping)
          }}
        />
      )}

      {/* Settings modal */}
      {showSettings && (
        <SettingsModal
          settings={settings}
          onClose={() => setShowSettings(false)}
          onUpdate={(next) => {
            setSettings(next)
            setSelectedStore(next.preferred_store)
          }}
          onMenuRefreshed={() => void loadAllData()}
        />
      )}
    </div>
  )
}
