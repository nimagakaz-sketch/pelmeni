import { useState } from 'react'
import { Bell, RefreshCw, X } from 'lucide-react'
import { api } from '../lib/api'
import { hapticImpact, hapticSelection } from '../lib/telegram'
import { STORE_META, type StoreChain, type UserSettings } from '../types/api'

interface SettingsModalProps {
  settings: UserSettings | null
  onClose: () => void
  onUpdate: (next: UserSettings) => void
  onMenuRefreshed: () => void
}

const STORES: StoreChain[] = ['pyaterochka', 'magnit', 'lenta']

export function SettingsModal({
  settings,
  onClose,
  onUpdate,
  onMenuRefreshed,
}: SettingsModalProps) {
  const [scraping, setScraping] = useState(false)

  const toggleDigest = async () => {
    if (!settings) return
    hapticSelection()
    const updated = await api.updateMySettings({
      daily_digest_enabled: !settings.daily_digest_enabled,
    })
    onUpdate(updated)
  }

  const selectStore = async (store: StoreChain) => {
    hapticSelection()
    const updated = await api.updateMySettings({ preferred_store: store })
    onUpdate(updated)
  }

  const runManualScrape = async () => {
    hapticImpact('medium')
    setScraping(true)
    try {
      await api.triggerScrapeNow(true)
      onMenuRefreshed()
    } finally {
      setScraping(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 backdrop-blur-sm">
      <div className="w-full max-w-xl rounded-t-[30px] bg-[var(--tg-secondary-bg)] p-5 pb-8 border-t border-white/15">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold">Настройки</h2>
          <button
            type="button"
            onClick={onClose}
            className="grid h-8 w-8 place-items-center rounded-full bg-white/10"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4">
          {/* Morning digest toggle */}
          <div className="flex items-center justify-between rounded-2xl bg-black/15 p-3.5">
            <div className="flex items-center gap-3">
              <div className="grid h-9 w-9 place-items-center rounded-full bg-[var(--tg-accent)]/20 text-[var(--tg-accent)]">
                <Bell className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-semibold">Утренняя рассылка</div>
                <div className="text-xs text-[var(--tg-hint)]">
                  Анонс завтраков и обедов в 08:30 МСК
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={toggleDigest}
              className={`relative h-7 w-12 rounded-full transition-colors ${
                settings?.daily_digest_enabled ? 'bg-emerald-500' : 'bg-white/20'
              }`}
            >
              <span
                className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-transform ${
                  settings?.daily_digest_enabled ? 'left-[22px]' : 'left-0.5'
                }`}
              />
            </button>
          </div>

          {/* Preferred store */}
          <div className="rounded-2xl bg-black/15 p-3.5">
            <div className="mb-2 text-sm font-semibold">Магазин по умолчанию</div>
            <div className="grid grid-cols-3 gap-2">
              {STORES.map((store) => {
                const active = settings?.preferred_store === store
                return (
                  <button
                    key={store}
                    type="button"
                    onClick={() => selectStore(store)}
                    className={`rounded-xl py-2 text-xs font-semibold border transition-colors ${
                      active
                        ? 'border-[var(--tg-accent)] bg-[var(--tg-accent)]/20 text-[var(--tg-text)]'
                        : 'border-white/10 text-[var(--tg-hint)]'
                    }`}
                  >
                    {STORE_META[store].label}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Manual scrape trigger */}
          <button
            type="button"
            disabled={scraping}
            onClick={runManualScrape}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-black/20 px-4 py-3 text-sm font-semibold border border-white/10 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${scraping ? 'animate-spin' : ''}`} />
            <span>
              {scraping ? 'Обновляем рецепты и цены...' : 'Спарсить свежие блюда сейчас'}
            </span>
          </button>
        </div>
      </div>
    </div>
  )
}
