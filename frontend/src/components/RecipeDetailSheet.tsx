import { useEffect, useMemo, useState } from 'react'
import {
  Check,
  ChevronLeft,
  Clock,
  ExternalLink,
  Heart,
  ShoppingCart,
  Thermometer,
} from 'lucide-react'
import { api, resolveMediaUrl } from '../lib/api'
import { hapticImpact, hapticSelection, openExternalUrl } from '../lib/telegram'
import {
  STORE_META,
  type RecipeDetail,
  type StoreChain,
} from '../types/api'

interface RecipeDetailSheetProps {
  recipeId: number
  preferredStore: StoreChain
  onClose: () => void
  onToggleFavorite: (recipeId: number) => void
  onAddedToShopping: () => void
}

const STORES: StoreChain[] = ['pyaterochka', 'magnit', 'lenta']

export function RecipeDetailSheet({
  recipeId,
  preferredStore,
  onClose,
  onToggleFavorite,
  onAddedToShopping,
}: RecipeDetailSheetProps) {
  const [detail, setDetail] = useState<RecipeDetail | null>(null)
  const [servings, setServings] = useState<number>(2)
  const [selectedStore, setSelectedStore] = useState<StoreChain>(preferredStore)
  const [atHomeIds, setAtHomeIds] = useState<Set<number>>(new Set())
  const [loading, setLoading] = useState(true)
  const [addedFeedback, setAddedFeedback] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    api
      .getRecipeDetail(recipeId)
      .then((res) => {
        if (!active) return
        setDetail(res)
        setServings(res.servings)
        setSelectedStore(res.cheapest_store || preferredStore)
        setAtHomeIds(new Set())
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [recipeId, preferredStore])

  const scaleFactor = useMemo(() => {
    if (!detail) return 1
    return servings / Math.max(detail.servings, 1)
  }, [detail, servings])

  const storeTotals = useMemo(() => {
    const totals: Record<StoreChain, number> = {
      pyaterochka: 0,
      magnit: 0,
      lenta: 0,
    }
    if (!detail) return totals
    for (const ing of detail.ingredients) {
      if (atHomeIds.has(ing.id)) continue
      for (const st of STORES) {
        const price = ing.prices[st]?.proportional_price_rub ?? 0
        totals[st] += price * scaleFactor
      }
    }
    for (const st of STORES) {
      totals[st] = Math.round(totals[st])
    }
    return totals
  }, [detail, atHomeIds, scaleFactor])

  const cheapestStore = useMemo(() => {
    return STORES.reduce((best, cur) =>
      storeTotals[cur] < storeTotals[best] ? cur : best,
    )
  }, [storeTotals])

  const toggleAtHome = (ingRowId: number) => {
    hapticSelection()
    setAtHomeIds((prev) => {
      const next = new Set(prev)
      if (next.has(ingRowId)) {
        next.delete(ingRowId)
      } else {
        next.add(ingRowId)
      }
      return next
    })
  }

  const handleAddMissingToShopping = async () => {
    if (!detail) return
    const missing = detail.ingredients
      .filter((ing) => !atHomeIds.has(ing.id))
      .map((ing) => {
        const grams = Math.round(ing.weight_grams * scaleFactor)
        return {
          ingredient_id: ing.ingredient_id,
          title: ing.raw_name || ing.name,
          weight_grams: grams,
          amount_display: `${grams} г`,
        }
      })
    if (missing.length === 0) return

    hapticImpact('medium')
    await api.addToShoppingList(detail.id, missing)
    setAddedFeedback(true)
    onAddedToShopping()
    window.setTimeout(() => setAddedFeedback(false), 2000)
  }

  if (loading || !detail) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--tg-bg)]">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-[var(--tg-accent)] border-t-transparent" />
      </div>
    )
  }

  const imgSrc = resolveMediaUrl(detail.image_path)

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-[var(--tg-bg)] pb-16">
      {/* Hero image */}
      <div className="relative h-72 w-full bg-black/30">
        {imgSrc && (
          <img
            src={imgSrc}
            alt={detail.title}
            className="h-full w-full object-cover"
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/25 to-black/40" />

        <div className="absolute left-4 right-4 top-4 flex items-center justify-between">
          <button
            type="button"
            onClick={() => {
              hapticImpact('light')
              onClose()
            }}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-black/50 text-white backdrop-blur-md border border-white/15 active:scale-90"
          >
            <ChevronLeft className="h-5 w-5" />
          </button>

          <button
            type="button"
            onClick={() => {
              hapticImpact('medium')
              setDetail((prev) =>
                prev ? { ...prev, is_favorite: !prev.is_favorite } : prev,
              )
              onToggleFavorite(detail.id)
            }}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-black/50 text-white backdrop-blur-md border border-white/15 active:scale-90"
          >
            <Heart
              className={`h-5 w-5 ${
                detail.is_favorite ? 'fill-rose-500 text-rose-500' : 'text-white'
              }`}
            />
          </button>
        </div>

        <div className="absolute bottom-4 left-4 right-4">
          <div className="mb-2 inline-flex items-center gap-2 rounded-full bg-black/60 px-3 py-1 text-xs font-semibold text-white backdrop-blur-md border border-white/15">
            <Thermometer className="h-3.5 w-3.5 text-orange-400" />
            <span>{detail.airfryer_temp_c ?? 180}°C</span>
            <span className="opacity-50">•</span>
            <Clock className="h-3.5 w-3.5 text-sky-400" />
            <span>{detail.airfryer_time_min ?? 15} мин</span>
          </div>
          <h1 className="text-xl font-bold leading-tight text-white">
            {detail.title}
          </h1>
        </div>
      </div>

      <div className="mx-auto max-w-xl space-y-5 px-4 pt-4">
        {detail.description && (
          <p className="text-sm leading-relaxed text-[var(--tg-hint)]">
            {detail.description}
          </p>
        )}

        {/* КБЖУ + калькулятор порций */}
        <section className="rounded-[24px] bg-[var(--tg-secondary-bg)] p-4 border border-white/10">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-bold">КБЖУ на 1 порцию</h2>
              <p className="text-[11px] text-[var(--tg-hint)]">
                На 100 г: {Math.round(detail.nutrition.calories_per_100g)} ккал · Б{' '}
                {detail.nutrition.protein_per_100g} · Ж {detail.nutrition.fat_per_100g} · У{' '}
                {detail.nutrition.carbs_per_100g}
              </p>
            </div>
            <div className="flex items-center gap-1 rounded-full bg-black/20 p-1">
              {[1, 2, 4].map((cnt) => (
                <button
                  key={cnt}
                  type="button"
                  onClick={() => {
                    hapticSelection()
                    setServings(cnt)
                  }}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
                    servings === cnt
                      ? 'bg-[var(--tg-accent)] text-[var(--tg-accent-text)]'
                      : 'text-[var(--tg-hint)]'
                  }`}
                >
                  {cnt} {cnt === 1 ? 'порц.' : 'порц.'}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-4 gap-2 text-center">
            {[
              {
                label: 'Ккал',
                val: Math.round(detail.nutrition.calories_per_serving),
                accent: 'text-amber-400',
              },
              {
                label: 'Белки',
                val: `${Math.round(detail.nutrition.protein_per_serving)} г`,
                accent: 'text-sky-400',
              },
              {
                label: 'Жиры',
                val: `${Math.round(detail.nutrition.fat_per_serving)} г`,
                accent: 'text-rose-400',
              },
              {
                label: 'Углеводы',
                val: `${Math.round(detail.nutrition.carbs_per_serving)} г`,
                accent: 'text-emerald-400',
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-2xl bg-black/15 px-2 py-2.5"
              >
                <div className={`text-base font-bold ${item.accent}`}>{item.val}</div>
                <div className="text-[11px] text-[var(--tg-hint)]">{item.label}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Сравнение магазинов */}
        <section className="rounded-[24px] bg-[var(--tg-secondary-bg)] p-4 border border-white/10">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-bold">Стоимость корзины ({servings} порц.)</h2>
            <span className="text-[11px] text-[var(--tg-hint)]">
              Выгоднее: {STORE_META[cheapestStore].label}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            {STORES.map((store) => {
              const meta = STORE_META[store]
              const isSelected = selectedStore === store
              const isCheapest = cheapestStore === store
              return (
                <button
                  key={store}
                  type="button"
                  onClick={() => {
                    hapticSelection()
                    setSelectedStore(store)
                  }}
                  className={`relative rounded-2xl p-2.5 text-left transition-all border ${
                    isSelected
                      ? 'border-[var(--tg-accent)] bg-[var(--tg-accent)]/12'
                      : 'border-white/10 bg-black/15'
                  }`}
                >
                  {isCheapest && (
                    <span className="mb-1 inline-block rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold text-emerald-400">
                      Дешевле
                    </span>
                  )}
                  <div className="text-xs font-semibold" style={{ color: meta.color }}>
                    {meta.label}
                  </div>
                  <div className="mt-0.5 text-base font-bold">
                    {storeTotals[store]} ₽
                  </div>
                </button>
              )
            })}
          </div>
        </section>

        {/* Интерактивный чек-лист ингредиентов */}
        <section className="rounded-[24px] bg-[var(--tg-secondary-bg)] p-4 border border-white/10">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold">Ингредиенты</h2>
              <p className="text-[11px] text-[var(--tg-hint)]">
                Отметьте продукты, которые уже есть дома
              </p>
            </div>
            <div className="text-right">
              <div className="text-xs text-[var(--tg-hint)]">К покупке</div>
              <div className="text-sm font-bold text-emerald-400">
                {storeTotals[selectedStore]} ₽
              </div>
            </div>
          </div>

          <ul className="divide-y divide-white/10">
            {detail.ingredients.map((ing) => {
              const checked = atHomeIds.has(ing.id)
              const scaledGrams = Math.round(ing.weight_grams * scaleFactor)
              const storePrice = ing.prices[selectedStore]
              const propPrice = storePrice
                ? Math.round(storePrice.proportional_price_rub * scaleFactor)
                : 0

              return (
                <li
                  key={ing.id}
                  onClick={() => toggleAtHome(ing.id)}
                  className="flex items-center justify-between gap-3 py-3 cursor-pointer select-none"
                >
                  <div className="flex items-start gap-3">
                    <span
                      className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-md border transition-colors ${
                        checked
                          ? 'border-emerald-500 bg-emerald-500 text-white'
                          : 'border-white/25 bg-transparent'
                      }`}
                    >
                      {checked && <Check className="h-3.5 w-3.5" />}
                    </span>
                    <div className={checked ? 'opacity-45 line-through' : ''}>
                      <div className="text-sm font-medium capitalize">
                        {ing.raw_name}
                      </div>
                      <div className="text-xs text-[var(--tg-hint)]">
                        {scaledGrams} г
                        {storePrice && (
                          <span>
                            {' '}
                            · в магазине: {Math.round(storePrice.package_price_rub)} ₽ за{' '}
                            {Math.round(storePrice.package_weight_g)} г
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div
                    className={`shrink-0 text-right text-sm font-semibold ${
                      checked ? 'opacity-40 line-through' : ''
                    }`}
                  >
                    ~{propPrice} ₽
                  </div>
                </li>
              )
            })}
          </ul>

          <button
            type="button"
            onClick={handleAddMissingToShopping}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-[var(--tg-accent)] px-4 py-3 text-sm font-semibold text-[var(--tg-accent-text)] transition-transform active:scale-[0.98]"
          >
            <ShoppingCart className="h-4 w-4" />
            <span>
              {addedFeedback
                ? 'Добавлено в список покупок ✓'
                : 'Добавить недостающее в покупки'}
            </span>
          </button>
        </section>

        {/* Пошаговая инструкция */}
        <section className="rounded-[24px] bg-[var(--tg-secondary-bg)] p-4 border border-white/10">
          <h2 className="mb-3 text-sm font-bold">Приготовление</h2>
          <ol className="space-y-3">
            {detail.steps.map((st) => (
              <li key={st.step} className="flex gap-3">
                <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-[var(--tg-accent)]/20 text-xs font-bold text-[var(--tg-accent)]">
                  {st.step}
                </span>
                <p className="text-sm leading-relaxed">{st.text}</p>
              </li>
            ))}
          </ol>

          {detail.source_url.startsWith('http') && (
            <button
              type="button"
              onClick={() => openExternalUrl(detail.source_url)}
              className="mt-4 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--tg-accent)]"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              <span>Источник: {detail.source_site}</span>
            </button>
          )}
        </section>
      </div>
    </div>
  )
}
