export interface TgWebAppUser {
  id: number
  first_name?: string
  last_name?: string
  username?: string
  photo_url?: string
}

interface TelegramWebApp {
  initData?: string
  initDataUnsafe?: {
    user?: TgWebAppUser
  }
  colorScheme?: 'light' | 'dark'
  themeParams?: Record<string, string>
  ready?: () => void
  expand?: () => void
  onEvent?: (eventType: string, cb: () => void) => void
  offEvent?: (eventType: string, cb: () => void) => void
  openLink?: (url: string) => void
  HapticFeedback?: {
    impactOccurred?: (style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft') => void
    selectionChanged?: () => void
    notificationOccurred?: (type: 'error' | 'success' | 'warning') => void
  }
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebApp
    }
  }
}

export function getWebApp(): TelegramWebApp | undefined {
  return window.Telegram?.WebApp
}

export function applyTelegramTheme(): 'light' | 'dark' {
  const wa = getWebApp()
  const scheme = wa?.colorScheme || 'dark'
  const tp = wa?.themeParams || {}
  const root = document.documentElement

  root.dataset.theme = scheme
  root.style.colorScheme = scheme

  const isLight = scheme === 'light'
  root.style.setProperty('--tg-bg', tp.bg_color || (isLight ? '#f2f2f7' : '#000000'))
  root.style.setProperty(
    '--tg-secondary-bg',
    tp.secondary_bg_color || (isLight ? '#ffffff' : '#1c1c1e'),
  )
  root.style.setProperty('--tg-text', tp.text_color || (isLight ? '#111114' : '#ffffff'))
  root.style.setProperty('--tg-hint', tp.hint_color || (isLight ? '#6c6c70' : '#9a9aa0'))
  root.style.setProperty('--tg-accent', tp.button_color || '#3a8bf7')
  root.style.setProperty('--tg-accent-text', tp.button_text_color || '#ffffff')
  return scheme
}

export function initTelegramWebApp(onThemeChange?: (scheme: 'light' | 'dark') => void) {
  const wa = getWebApp()
  try {
    wa?.ready?.()
    wa?.expand?.()
  } catch {
    // Running outside Telegram
  }
  const initial = applyTelegramTheme()

  const handler = () => {
    const next = applyTelegramTheme()
    onThemeChange?.(next)
  }
  wa?.onEvent?.('themeChanged', handler)
  return {
    scheme: initial,
    cleanup: () => wa?.offEvent?.('themeChanged', handler),
  }
}

export function getTelegramUser(): TgWebAppUser | null {
  return getWebApp()?.initDataUnsafe?.user || null
}

export function getInitData(): string {
  return getWebApp()?.initData || ''
}

export function hapticSelection() {
  try {
    getWebApp()?.HapticFeedback?.selectionChanged?.()
  } catch {
    // ignore outside Telegram
  }
}

export function hapticImpact(style: 'light' | 'medium' = 'light') {
  try {
    getWebApp()?.HapticFeedback?.impactOccurred?.(style)
  } catch {
    // ignore outside Telegram
  }
}

export function openExternalUrl(url: string) {
  const wa = getWebApp()
  if (wa?.openLink) {
    wa.openLink(url)
  } else {
    window.open(url, '_blank', 'noopener,noreferrer')
  }
}
