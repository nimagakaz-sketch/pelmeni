import { Check, RefreshCw, Trash2 } from 'lucide-react'
import { hapticImpact, hapticSelection } from '../lib/telegram'
import {
  STORE_META,
  type ShoppingListResponse,
  type StoreChain,
} from '../types/api'

interface ShoppingListViewProps {
  data: ShoppingListResponse | null
  selectedStore: StoreChain
  onSelectStore: (store: StoreChain) => void
  onToggleItem: (id: number) => void
  onDeleteItem: (id: number) => void
  onClearChecked: () => void
  onRefresh: () => void
}

const STORES: StoreChain[] = ['pyaterochka', 'magnit', 'lenta']

export function ShoppingListView({
  data,
  selectedStore,
  onSelectStore,
  onToggleItem,
  onDeleteItem,
  onClearChecked,
  onRefresh,
}: ShoppingListViewProps) {
  if (!data) {
    return (
      <div className="py-16 text-center text-sm text-[var(--tg-hint)]">
        Загрузка списка покупок...
      </div>
    )
  }

  const hasChecked = data.items.some((i) => i.is_checked)

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold">Список покупок</h2>
          <p className="text-xs text-[var(--tg-hint)]">
            Сравните итоговую корзину в 3 сетях
          </p>
        </div>
        <div className="flex items-center gap-2">
          {hasChecked && (
            <button
              type="button"
              onClick={() => {
                hapticImpact('light')
                onClearChecked()
              }}
              className="rounded-full bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-400"
            >
              Очистить купленное
            </button>
          )}
          <button
            type="button"
            onClick={onRefresh}
            aria-label="Обновить цены"
            className="grid h-8 w-8 place-items-center rounded-full bg-[var(--tg-secondary-bg)] border border-white/10"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Store switcher */}
      <div className="grid grid-cols-3 gap-2">
        {STORES.map((store) => {
          const meta = STORE_META[store]
          const isSelected = selectedStore === store
          const isCheapest = data.cheapest_store === store && data.items.length > 0
          return (
            <button
              key={store}
              type="button"
              onClick={() => {
                hapticSelection()
                onSelectStore(store)
              }}
              className={`rounded-2xl p-2.5 text-left border transition-all ${
                isSelected
                  ? 'border-[var(--tg-accent)] bg-[var(--tg-accent)]/12'
                  : 'border-white/10 bg-[var(--tg-secondary-bg)]'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold" style={{ color: meta.color }}>
                  {meta.short}
                </span>
                {isCheapest && (
                  <span className="rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[9px] font-bold text-emerald-400">
                    MIN
                  </span>
                )}
              </div>
              <div className="mt-1 text-base font-bold">
                {Math.round(data.store_totals_rub[store] ?? 0)} ₽
              </div>
            </button>
          )
        })}
      </div>

      {data.items.length === 0 ? (
        <div className="rounded-[26px] bg-[var(--tg-secondary-bg)] p-8 text-center border border-white/10">
          <div className="text-3xl mb-2">🛒</div>
          <div className="font-semibold mb-1">Список покупок пуст</div>
          <p className="text-xs text-[var(--tg-hint)]">
            Откройте любой рецепт, отметьте что уже есть дома и нажмите «Добавить
            недостающее в покупки».
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-white/10 rounded-[26px] bg-[var(--tg-secondary-bg)] px-4 border border-white/10">
          {data.items.map((item) => {
            const storePrice = item.prices[selectedStore]
            return (
              <li
                key={item.id}
                className="flex items-center justify-between gap-3 py-3.5"
              >
                <button
                  type="button"
                  onClick={() => {
                    hapticSelection()
                    onToggleItem(item.id)
                  }}
                  className="flex flex-1 items-center gap-3 text-left"
                >
                  <span
                    className={`grid h-5 w-5 shrink-0 place-items-center rounded-md border ${
                      item.is_checked
                        ? 'border-emerald-500 bg-emerald-500 text-white'
                        : 'border-white/25'
                    }`}
                  >
                    {item.is_checked && <Check className="h-3.5 w-3.5" />}
                  </span>
                  <div className={item.is_checked ? 'opacity-45 line-through' : ''}>
                    <div className="text-sm font-medium capitalize">{item.title}</div>
                    <div className="text-xs text-[var(--tg-hint)]">
                      {item.amount_display || `${Math.round(item.weight_grams)} г`}
                      {storePrice && (
                        <span> · уп. {Math.round(storePrice.package_price_rub)} ₽</span>
                      )}
                    </div>
                  </div>
                </button>

                <div className="flex items-center gap-2">
                  <span
                    className={`text-sm font-semibold ${
                      item.is_checked ? 'opacity-40 line-through' : ''
                    }`}
                  >
                    ~{Math.round(storePrice?.proportional_price_rub ?? 0)} ₽
                  </span>
                  <button
                    type="button"
                    aria-label="Удалить"
                    onClick={() => {
                      hapticImpact('light')
                      onDeleteItem(item.id)
                    }}
                    className="grid h-7 w-7 place-items-center rounded-full text-[var(--tg-hint)] hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
