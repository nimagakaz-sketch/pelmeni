import { Clock, Flame, Heart, Thermometer } from 'lucide-react'
import { resolveMediaUrl } from '../lib/api'
import { hapticImpact } from '../lib/telegram'
import { STORE_META, type RecipeSummary } from '../types/api'

interface RecipeCardProps {
  recipe: RecipeSummary
  onOpen: (recipeId: number) => void
  onToggleFavorite: (recipeId: number) => void
}

export function RecipeCard({ recipe, onOpen, onToggleFavorite }: RecipeCardProps) {
  const imgSrc = resolveMediaUrl(recipe.image_path)
  const cheapestMeta = STORE_META[recipe.cheapest_store]

  return (
    <article
      onClick={() => {
        hapticImpact('light')
        onOpen(recipe.id)
      }}
      className="group relative overflow-hidden rounded-[26px] border border-white/10 bg-[var(--tg-secondary-bg)] shadow-lg transition-transform active:scale-[0.985] cursor-pointer"
    >
      <div className="relative h-48 w-full overflow-hidden bg-black/30">
        {imgSrc ? (
          <img
            src={imgSrc}
            alt={recipe.title}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-sm opacity-50">
            Нет фото
          </div>
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent" />

        {/* Air fryer mode badge */}
        <div className="absolute left-3.5 top-3.5 flex items-center gap-1.5 rounded-full bg-black/55 px-3 py-1 text-xs font-semibold text-white backdrop-blur-md border border-white/15">
          <Thermometer className="h-3.5 w-3.5 text-orange-400" />
          <span>{recipe.airfryer_temp_c ?? 180}°C</span>
          <span className="opacity-50">•</span>
          <Clock className="h-3.5 w-3.5 text-sky-400" />
          <span>{recipe.airfryer_time_min ?? 15} мин</span>
        </div>

        {/* Favorite button */}
        <button
          type="button"
          aria-label="В избранное"
          onClick={(e) => {
            e.stopPropagation()
            hapticImpact('medium')
            onToggleFavorite(recipe.id)
          }}
          className="absolute right-3.5 top-3.5 grid h-9 w-9 place-items-center rounded-full bg-black/50 text-white backdrop-blur-md border border-white/15 transition-transform active:scale-90"
        >
          <Heart
            className={`h-4 w-4 transition-colors ${
              recipe.is_favorite ? 'fill-rose-500 text-rose-500' : 'text-white'
            }`}
          />
        </button>

        {/* Title overlay */}
        <div className="absolute bottom-3 left-3.5 right-3.5">
          <h3 className="text-[17px] font-bold leading-snug text-white line-clamp-2">
            {recipe.title}
          </h3>
        </div>
      </div>

      {/* Bottom metrics */}
      <div className="flex items-center justify-between gap-2 px-4 py-3">
        <div className="flex items-center gap-3 text-xs font-medium text-[var(--tg-hint)]">
          <span className="inline-flex items-center gap-1 text-[var(--tg-text)] font-semibold">
            <Flame className="h-3.5 w-3.5 text-amber-500" />
            {Math.round(recipe.calories_per_serving)} ккал
          </span>
          <span>• {recipe.servings} порц.</span>
        </div>

        <div className="flex items-center gap-1.5">
          <span
            className="rounded-full px-2 py-0.5 text-[11px] font-semibold"
            style={{ color: cheapestMeta.color, backgroundColor: cheapestMeta.badgeBg }}
          >
            {cheapestMeta.short}
          </span>
          <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-bold text-emerald-400">
            от {Math.round(recipe.min_basket_price_rub)} ₽
          </span>
        </div>
      </div>
    </article>
  )
}
