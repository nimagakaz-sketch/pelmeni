import { useEffect, useRef } from 'react'
import { hapticSelection } from '../lib/telegram'
import '../styles/liquid-glass.css'

export type TabKey = 'menu' | 'favorites' | 'shopping'

interface LiquidGlassTabBarProps {
  activeTab: TabKey
  onTabChange: (tab: TabKey) => void
  shoppingCount?: number
  favoritesCount?: number
}

const TAB_KEYS: TabKey[] = ['menu', 'favorites', 'shopping']

const surf = (x: number) => Math.pow(1 - Math.pow(1 - x, 4), 0.25)

function profile(T: number, B: number, ior: number, N = 128) {
  const eta = 1 / ior
  const p = new Float64Array(N)
  for (let i = 0; i < N; i++) {
    const x = i / N
    const y = surf(x)
    const dx = x < 1 ? 1e-4 : -1e-4
    const d = (surf(x + dx) - y) / dx
    const m = Math.hypot(d, 1)
    const nx = -d / m
    const ny = -1 / m
    const k = 1 - eta * eta * (1 - ny * ny)
    if (k < 0) continue
    const s = Math.sqrt(k)
    p[i] = -(eta * ny + s) * nx * ((y * B + T) / (eta - (eta * ny + s) * ny))
  }
  return p
}

function maps(w: number, h: number, r: number, B: number, p: Float64Array, mx: number) {
  const mk = () => {
    const c = document.createElement('canvas')
    c.width = w
    c.height = h
    const x = c.getContext('2d')!
    return [c, x, x.createImageData(w, h)] as const
  }
  const [c1, x1, i1] = mk()
  const [c2, x2, i2] = mk()
  const a = i1.data
  const b = i2.data
  const N = p.length
  const wB = w - 2 * r
  const hB = h - 2 * r
  const Bs = B * 2.5
  const sx = Math.cos(Math.PI / 3)
  const sy = Math.sin(Math.PI / 3)

  for (let i = 0; i < a.length; i += 4) {
    a[i] = a[i + 1] = 128
    a[i + 3] = 255
  }
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const X = x < r ? x - r : x >= w - r ? x - r - wB : 0
      const Y = y < r ? y - r : y >= h - r ? y - r - hB : 0
      const d2 = X * X + Y * Y
      if (d2 > (r + 1) ** 2) continue
      const d = Math.sqrt(d2)
      if (!d) {
        b[(y * w + x) * 4 + 3] = 0
        continue
      }
      const op = d < r ? 1 : 1 - (d - r)
      const k = (y * w + x) * 4
      const cs = X / d
      const sn = Y / d
      const fs = r - d
      if (op <= 0) continue
      if (d2 >= Math.max(r - B, 0) ** 2) {
        const disp = p[Math.min(Math.max(((fs / B) * N) | 0, 0), N - 1)] || 0
        a[k] = (128 + ((-cs * disp) / mx) * 127 * op + 0.5) | 0
        a[k + 1] = (128 + ((-sn * disp) / mx) * 127 * op + 0.5) | 0
      }
      if (d2 >= Math.max(r - Bs, 0) ** 2) {
        const dot = Math.abs(cs * sx + -sn * sy)
        const edge = Math.sqrt(Math.max(0, 1 - (1 - fs) ** 2))
        const co = dot * edge
        const col = (255 * co) | 0
        b[k] = b[k + 1] = b[k + 2] = col
        b[k + 3] = (col * co * op) | 0
      }
    }
  }
  x1.putImageData(i1, 0, 0)
  x2.putImageData(i2, 0, 0)
  return [c1.toDataURL(), c2.toDataURL()] as const
}

function filterFor(el: HTMLElement, id: string) {
  const w = el.offsetWidth
  const h = el.offsetHeight
  if (w < 2 || h < 2) return ''
  const soft = !!el.dataset.soft
  const r = h / 2
  const B = Math.min(h * (soft ? 0.15 : 0.34), r - 1)
  const p = profile(h * (soft ? 0.2 : 0.42), B, soft ? 1.5 : 1.9)
  const mx = Math.max(...Array.from(p, Math.abs)) || 1
  const [disp, spec] = maps(w, h, r, B, p, mx)
  return `<filter id="${id}" x="0%" y="0%" width="100%" height="100%">
<feGaussianBlur in="SourceGraphic" stdDeviation="0.2" result="bl"/>
<feImage href="${disp}" x="0" y="0" width="${w}" height="${h}" result="dm"/>
<feDisplacementMap in="bl" in2="dm" scale="${mx * (soft ? 0.1 : id === 'lg-thumb' ? 0.45 : 0.4)}" xChannelSelector="R" yChannelSelector="G" result="dp"/>
<feColorMatrix in="dp" type="saturate" values="5" result="ds"/>
<feImage href="${spec}" x="0" y="0" width="${w}" height="${h}" result="sl"/>
<feComposite in="ds" in2="sl" operator="in" result="sm"/>
<feComponentTransfer in="sl" result="sf"><feFuncA type="linear" slope="${soft ? 0 : id === 'lg-thumb' ? 0.22 : 1}"/></feComponentTransfer>
<feBlend in="sm" in2="dp" mode="normal" result="ws"/>
<feBlend in="sf" in2="ws" mode="normal"/></filter>`
}

export function LiquidGlassTabBar({
  activeTab,
  onTabChange,
  shoppingCount = 0,
  favoritesCount = 0,
}: LiquidGlassTabBarProps) {
  const barRef = useRef<HTMLDivElement>(null)
  const baseRef = useRef<HTMLDivElement>(null)
  const filRef = useRef<HTMLDivElement>(null)
  const lensRef = useRef<HTMLDivElement>(null)
  const tabsRef = useRef<HTMLDivElement>(null)
  const defsRef = useRef<SVGDefsElement>(null)

  const onTabChangeRef = useRef(onTabChange)
  onTabChangeRef.current = onTabChange

  const targetRef = useRef(TAB_KEYS.indexOf(activeTab))

  // Sync external tab selection into droplet target & clone highlight
  useEffect(() => {
    const idx = Math.max(0, TAB_KEYS.indexOf(activeTab))
    targetRef.current = idx
    const tabsEl = tabsRef.current
    const lensEl = lensRef.current
    if (tabsEl) {
      Array.from(tabsEl.children).forEach((el, n) => el.classList.toggle('on', n === idx))
    }
    const clone = lensEl?.querySelector('.lg-tabs')
    if (clone) {
      Array.from(clone.children).forEach((el, n) => el.classList.toggle('on', n === idx))
    }
  }, [activeTab, shoppingCount, favoritesCount])

  useEffect(() => {
    const bar = barRef.current
    const base = baseRef.current
    const fil = filRef.current
    const lens = lensRef.current
    const tabsEl = tabsRef.current
    const defs = defsRef.current
    if (!bar || !base || !fil || !lens || !tabsEl || !defs) return

    const isChromium =
      /Chrome\//.test(navigator.userAgent) && !/CriOS|FxiOS|EdgiOS/.test(navigator.userAgent)
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    base.dataset.soft = '1'

    const syncClone = () => {
      lens.innerHTML = ''
      const clone = tabsEl.cloneNode(true) as HTMLDivElement
      clone.removeAttribute('id')
      clone.setAttribute('aria-hidden', 'true')
      clone.querySelectorAll('button').forEach((b) => {
        b.tabIndex = -1
      })
      lens.appendChild(clone)
      return Array.from(clone.children)
    }

    let cloneTabs = syncClone()
    const tabs = Array.from(tabsEl.children) as HTMLButtonElement[]

    const rebuild = () => {
      if (reducedMotion) return
      const bdEls: Array<[HTMLElement, string]> = [[base, 'bd-base']]
      const glassEls: Array<[HTMLElement, string]> = [[lens, 'lg-thumb']]
      defs.innerHTML = glassEls
        .concat(isChromium ? bdEls : [])
        .map(([el, id]) => filterFor(el, id))
        .join('')
      lens.style.filter = 'url(#lg-thumb)'
      if (isChromium) {
        const v = 'url(#bd-base) blur(4px) saturate(1.8)'
        base.style.backdropFilter = v
        ;(base.style as CSSStyleDeclaration & { webkitBackdropFilter?: string }).webkitBackdropFilter = v
      }
    }

    let rt: number | undefined
    const ro = new ResizeObserver(() => {
      window.clearTimeout(rt)
      rt = window.setTimeout(rebuild, 80)
    })
    ro.observe(lens)
    ro.observe(base)
    rebuild()

    const initialIdx = Math.max(0, targetRef.current)
    let dirv = 1
    let cur = initialIdx
    let vel = 0
    let press = 0
    let pvel = 0
    let down = false
    let grab = 0
    let active = initialIdx
    let hi = initialIdx
    let pRaw = initialIdx
    let pT = 0
    let pV = 0
    let mv = 0
    let mvv = 0
    let zz = 0
    let zzv = 0
    let wasMoving = false
    let lag = initialIdx
    let lagv = 0

    const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v))

    const highlight = (i: number) => {
      if (i === hi) return
      hi = i
      ;[tabs, cloneTabs].forEach((arr) =>
        arr.forEach((el, n) => el.classList.toggle('on', n === i)),
      )
    }

    const setActive = (i: number) => {
      highlight(i)
      targetRef.current = i
      if (i === active) return
      active = i
      hapticSelection()
      onTabChangeRef.current(TAB_KEYS[i])
    }

    const ptr = (e: PointerEvent) => {
      const rc = tabsEl.getBoundingClientRect()
      const w = tabs[0].offsetWidth || 1
      const pad = (rc.width - w * 3) / 2
      return (e.clientX - rc.left - pad) / w
    }

    const place = (p: number, now: number) => {
      const raw = p - 0.5 - grab
      targetRef.current = raw < 0 ? raw * 0.3 : raw > 2 ? 2 + (raw - 2) * 0.3 : raw
      if (pT) {
        const dt = Math.max(0.008, (now - pT) / 1000)
        pV += ((raw - pRaw) / dt - pV) * 0.35
      }
      pRaw = raw
      pT = now
      highlight(clamp(Math.round(raw), 0, 2))
    }

    const onDown = (e: PointerEvent) => {
      if (reducedMotion) return
      cloneTabs = syncClone()
      bar.setPointerCapture(e.pointerId)
      down = true
      bar.classList.add('down')
      pV = 0
      pT = 0
      const p = ptr(e)
      grab = Math.abs(p - (cur + 0.5)) < 0.5 ? p - (cur + 0.5) : 0
      place(p, e.timeStamp)
    }

    const onMove = (e: PointerEvent) => {
      if (down) place(ptr(e), e.timeStamp)
    }

    const onUp = (e: PointerEvent) => {
      if (!down) return
      down = false
      bar.classList.remove('down')
      if (e.timeStamp - pT > 90) pV = 0
      pV = clamp(pV, -9, 9)
      const dest = clamp(Math.round(pRaw + pV * 0.1), 0, 2)
      targetRef.current = dest
      setActive(dest)
      vel += pV * 0.22
    }

    const onTabClicks = tabs.map((el, n) => {
      const fn = (e: MouseEvent) => {
        if (reducedMotion || e.detail === 0) {
          targetRef.current = n
          setActive(n)
        }
      }
      el.addEventListener('click', fn)
      return () => el.removeEventListener('click', fn)
    })

    bar.addEventListener('pointerdown', onDown)
    bar.addEventListener('pointermove', onMove)
    bar.addEventListener('pointerup', onUp)
    bar.addEventListener('pointercancel', onUp)

    let rafId = 0
    let last = performance.now()

    const loop = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000 || 0.016)
      last = now
      const target = targetRef.current

      if (reducedMotion) {
        cur = target
        bar.style.setProperty('--x', cur.toFixed(4))
        bar.style.setProperty('--tx', '0')
        bar.style.setProperty('--sx', '1')
        bar.style.setProperty('--sy', '1')
        bar.style.setProperty('--p', '0')
        rafId = requestAnimationFrame(loop)
        return
      }

      const k = down ? 210 : 230
      const c = down ? 22 : 1.6 * Math.sqrt(230)
      const pk = 200
      const pc = 11
      const n = 4
      const h = dt / n
      for (let i = 0; i < n; i++) {
        vel += (-k * (cur - target) - c * vel) * h
        cur += vel * h
        pvel += (-pk * (press - (down ? 1 : 0)) - pc * pvel) * h
        press += pvel * h
        lagv += (-180 * (lag - cur) - 2 * Math.sqrt(180) * lagv) * h
        lag += lagv * h
      }

      const moving = Math.abs(cur - target) > 0.1 || Math.abs(vel) > 0.9
      if (wasMoving && !moving && !down) zzv -= 2.4
      if (!wasMoving && moving) zzv += 1.4
      wasMoving = moving
      const mk = moving ? 380 : 900
      const mc = 2 * Math.sqrt(mk)
      for (let i = 0; i < 4; i++) {
        mvv += (-mk * (mv - (moving ? 1 : 0)) - mc * mvv) * (dt / 4)
        mv += mvv * (dt / 4)
      }
      mv = clamp(mv, -0.2, 1.6)

      const zt = 0.02 * clamp(Math.abs(vel) / 6, 0, 1) + 0.04 * press
      for (let i = 0; i < 4; i++) {
        zzv += (-170 * (zz - zt) - 1.2 * Math.sqrt(170) * zzv) * (dt / 4)
        zz += zzv * (dt / 4)
      }
      zz = clamp(zz, -0.3, 0.3)

      const g = mv < 0 && press < 0.02 ? mv : Math.max(mv, press)
      const st = clamp(Math.abs(vel) * 0.055, 0, 0.26) * (down ? 1 : 0.6)
      const s = 1 + 0.05 * g + 0.06 * press
      const sy = 1 + 0.24 * g + 0.16 * press
      bar.style.setProperty('--x', cur.toFixed(4))

      const sm = (v: number, m: number, K: number) =>
        v <= m - K ? v : m - K * Math.exp(-(v - (m - K)) / K)
      const cx = 12 + cur * 273 + 136.5
      const horiz = (w: number) => [-sm(-(cx - w / 2), 48, 30), sm(cx + w / 2, 891, 30)]
      if (Math.abs(vel) > 0.6) dirv = Math.sign(vel)
      const jel = clamp((cur - lag) * dirv, -0.55, 0.55)
      let sxv = s * (1 + st) * (1 + 0.48 * jel) * (1 - 0.45 * zz)
      let syv = sy * (1 + zz)
      sxv = Math.min(sxv, 1.38)
      let [Lc, Rc] = horiz(252 * sxv)
      const cmp = Math.max(0, 1 - (Rc - Lc) / (252 * sxv))
      vel *= 1 - Math.min(0.3, cmp * 4 * dt)
      syv *= 1 + 0.45 * cmp
      const h0 = 165 * syv
      const h1 = sm(h0, 214, 14)
      sxv *= Math.sqrt(h0 / h1)
      syv = h1 / 165
      ;[Lc, Rc] = horiz(252 * sxv)

      bar.style.setProperty('--tx', ((Lc + Rc) / 2 - cx).toFixed(3))
      bar.style.setProperty('--sx', ((Rc - Lc) / 252).toFixed(4))
      bar.style.setProperty('--sy', syv.toFixed(4))
      bar.style.setProperty('--p', clamp(g, 0, 1).toFixed(3))

      const U = bar.offsetWidth / 843
      const r = 82.5 * syv
      const cy = 95
      const ex = r - cy
      let d = ''
      if (ex > 1.5 && U > 0) {
        const OX = 60
        const OY = 40
        const f = (x: number, y: number) =>
          ((x + OX) * U).toFixed(1) + ' ' + ((y + OY) * U).toFixed(1)
        const FLAT0 = 95
        const FLAT1 = 748
        const phi0 = Math.asin(cy / r)
        const hc = Math.sqrt(r * r - cy * cy)
        const build = (kVal: number, side: number, vert: number) => {
          const phi1 = Math.asin(Math.min(1, (cy + kVal * ex) / r))
          const cc = side > 0 ? Rc - r : Lc + r
          const px = cc + side * r * Math.cos(phi1)
          const py = -(r * Math.sin(phi1) - cy)
          const tt = -py / Math.cos(phi1)
          const Cx = px + side * tt * Math.sin(phi1)
          const P0x = Cx + side * Math.abs(Cx - px) * 2
          const xi = cc + side * hc
          if (side > 0 ? P0x > FLAT1 : P0x < FLAT0) return null
          const Y = (y: number) => (vert > 0 ? y : 190 - y)
          let pth = `M${f(xi, Y(0))} L${f(P0x, Y(0))} Q${f(Cx, Y(0))} ${f(px, Y(py))}`
          for (let a = 1; a <= 8; a++) {
            const ph = phi1 + ((phi0 - phi1) * a) / 8
            pth += ` L${f(cc + side * r * Math.cos(ph), Y(-(r * Math.sin(ph) - cy)))}`
          }
          return pth + ' Z'
        }
        for (const side of [1, -1]) {
          for (const vert of [1, -1]) {
            for (const kVal of [0.95, 0.65, 0.4]) {
              const q = build(kVal, side, vert)
              if (q) {
                d += q
                break
              }
            }
          }
        }
      }
      const clipVal = d ? `path('${d}')` : 'path("M0 0 Z")'
      fil.style.clipPath = clipVal
      ;(fil.style as CSSStyleDeclaration & { webkitClipPath?: string }).webkitClipPath = clipVal

      rafId = requestAnimationFrame(loop)
    }

    rafId = requestAnimationFrame(loop)

    return () => {
      cancelAnimationFrame(rafId)
      window.clearTimeout(rt)
      ro.disconnect()
      bar.removeEventListener('pointerdown', onDown)
      bar.removeEventListener('pointermove', onMove)
      bar.removeEventListener('pointerup', onUp)
      bar.removeEventListener('pointercancel', onUp)
      onTabClicks.forEach((off) => off())
    }
  }, [])

  return (
    <>
      <div className="lg-dock">
        <div
          className="lg-bar"
          id="bar"
          ref={barRef}
          style={
            {
              '--x': 0,
              '--tx': 0,
              '--sx': 1,
              '--sy': 1,
              '--p': 0,
            } as React.CSSProperties
          }
        >
          <div className="lg-matte lg-base" ref={baseRef} />
          <div className="lg-fil" ref={filRef} />
          <div className="lg-solid" />
          <div className="lg-tabs" ref={tabsRef}>
            <button
              type="button"
              className={`lg-tab ${activeTab === 'menu' ? 'on' : ''}`}
              aria-label="Меню дня"
            >
              <span className="lg-ico">
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <path d="M13.5 2.4c.4 2.4-.7 4.2-2.2 5.6-1.4 1.3-2.3 2.5-2.3 4.1 0 1.4.9 2.6 2.1 3.1-.5-.8-.6-1.9-.1-2.8.5-.9 1.5-1.5 2.4-2.3.5 1.4 1.6 2.3 1.6 3.9 0 1-.4 1.9-1.1 2.6 2.1-.6 3.6-2.6 3.6-5.1 0-3.5-2.1-6.5-4-9.1zM12 21.5a6.5 6.5 0 0 1-6.5-6.5c0-3.2 2.1-5.8 4.2-7.8.4-.4.9-.8 1.3-1.2-.2 1.2.2 2.3.9 3.1.9 1 1.6 2 1.6 3.4 0 .8-.3 1.5-.8 2.1.8-.3 1.5-1.1 1.7-2 .7.8 1.1 1.8 1.1 2.9 0 3.3-1.6 6-3.5 6z" />
                </svg>
              </span>
              <span>Меню дня</span>
            </button>

            <button
              type="button"
              className={`lg-tab ${activeTab === 'favorites' ? 'on' : ''}`}
              aria-label="Избранное"
            >
              <span className="lg-ico">
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z" />
                </svg>
                {favoritesCount > 0 && <span className="lg-badge">{favoritesCount}</span>}
              </span>
              <span>Избранное</span>
            </button>

            <button
              type="button"
              className={`lg-tab ${activeTab === 'shopping' ? 'on' : ''}`}
              aria-label="Покупки"
            >
              <span className="lg-ico">
                <svg viewBox="0 0 24 24" fill="currentColor">
                  <path d="M7 18c-1.1 0-1.99.9-1.99 2S5.9 22 7 22s2-.9 2-2-.9-2-2-2zm10 0c-1.1 0-1.99.9-1.99 2s.89 2 1.99 2 2-.9 2-2-.9-2-2-2zM7.17 14.75l.03-.12.9-1.63h7.45c.75 0 1.41-.41 1.75-1.03l3.58-6.49A1 1 0 0 0 20 4H5.21l-.94-2H1v2h2l3.6 7.59-1.35 2.44C4.52 15.37 5.48 17 7 17h12v-2H7.42c-.14 0-.25-.11-.25-.25z" />
                </svg>
                {shoppingCount > 0 && <span className="lg-badge">{shoppingCount}</span>}
              </span>
              <span>Покупки</span>
            </button>
          </div>
          <div className="lg-glass lg-thumb">
            <div className="lg-lens" ref={lensRef} />
          </div>
        </div>
      </div>

      <svg
        width="0"
        height="0"
        style={{ position: 'absolute', pointerEvents: 'none' }}
        colorInterpolationFilters="sRGB"
      >
        <defs ref={defsRef} />
      </svg>
    </>
  )
}
