import type { Lang } from '../store/ui'

const locale = (lang: Lang) => (lang === 'fr' ? 'fr-FR' : 'en-GB')

export function fmtMoney(v: number | null | undefined, lang: Lang = 'en', decimals?: number): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const d = decimals ?? (Math.abs(v) >= 1000 ? 0 : 2)
  return new Intl.NumberFormat(locale(lang), {
    style: 'currency', currency: 'EUR', minimumFractionDigits: d, maximumFractionDigits: d,
  }).format(v)
}

export function fmtCompactMoney(v: number | null | undefined, lang: Lang = 'en'): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return new Intl.NumberFormat(locale(lang), {
    style: 'currency', currency: 'EUR', notation: 'compact', maximumFractionDigits: 1,
  }).format(v)
}

export function fmtNumber(v: number | null | undefined, lang: Lang = 'en', decimals = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return new Intl.NumberFormat(locale(lang), { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(v)
}

/** Rates may be expressed as 0..1 ratios or 0..100 percentages; normalise to a ratio. */
export function toRatio(v: number | null | undefined): number {
  if (v === null || v === undefined || Number.isNaN(v)) return 0
  return v > 1 ? v / 100 : v
}

export function fmtPct(v: number | null | undefined, lang: Lang = 'en', decimals = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return new Intl.NumberFormat(locale(lang), { style: 'percent', minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(toRatio(v))
}

export function fmtDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return '—'
  const s = Math.max(0, Math.round(seconds))
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m}m ${String(s % 60).padStart(2, '0')}s`
  const h = Math.floor(m / 60)
  if (h < 48) return `${h}h ${String(m % 60).padStart(2, '0')}m`
  return `${Math.floor(h / 24)}d ${h % 24}h`
}

export function fmtMs(ms: number | null | undefined): string {
  if (ms === null || ms === undefined || Number.isNaN(ms)) return '—'
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(ms < 10000 ? 2 : 1)} s`
}

export function fmtTime(iso: string | null | undefined, lang: Lang = 'en', withSeconds = true): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleTimeString(locale(lang), { hour: '2-digit', minute: '2-digit', second: withSeconds ? '2-digit' : undefined })
}

export function fmtDateTime(iso: string | null | undefined, lang: Lang = 'en'): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString(locale(lang), { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export function fmtDate(iso: string | null | undefined, lang: Lang = 'en'): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString(locale(lang), { weekday: 'short', day: '2-digit', month: 'short' })
}

export function fmtRelative(iso: string | null | undefined, now: number, lang: Lang = 'en'): string {
  if (!iso) return '—'
  const t = new Date(iso).getTime()
  if (Number.isNaN(t)) return '—'
  const diff = Math.round((t - now) / 1000)
  const rtf = new Intl.RelativeTimeFormat(locale(lang), { numeric: 'auto', style: 'short' })
  const abs = Math.abs(diff)
  if (abs < 60) return rtf.format(diff, 'second')
  if (abs < 3600) return rtf.format(Math.round(diff / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(diff / 3600), 'hour')
  return rtf.format(Math.round(diff / 86400), 'day')
}

export function humanize(v: string | null | undefined): string {
  if (!v) return '—'
  const s = v.replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').trim()
  return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase()
}

export function shortHash(h: string | null | undefined, n = 8): string {
  if (!h) return '—'
  return h.length > n * 2 ? `${h.slice(0, n)}…${h.slice(-4)}` : h
}

export function cx(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(' ')
}
