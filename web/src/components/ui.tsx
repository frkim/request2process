import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { animate, motion } from 'motion/react'
import { AlertTriangle, CheckCircle2, Clock, Inbox, Loader2, RefreshCw, ShieldAlert } from 'lucide-react'
import type { AutonomyLevel, SlaStatus, State } from '../api/types'
import { AUTONOMY_TONE, SLA_TONE, STATE_TONE, TONE, type Tone } from '../utils/meta'
import { cx, fmtDuration } from '../utils/format'
import { useReducedMotion } from '../utils/hooks'
import { errorMessage } from '../api/client'
import { useT } from '../i18n'

/* ------------------------------------------------------------------ Layout */

export function PageHeader({ title, subtitle, actions, icon }: { title: string; subtitle?: string; actions?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="flex items-center gap-3">
        {icon && <div className="grid size-10 place-items-center rounded-xl bg-accent-gradient text-white shadow-lg shadow-indigo-500/25">{icon}</div>}
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-fg sm:text-2xl">{title}</h1>
          {subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function Panel({ title, subtitle, actions, children, className, bodyClassName, icon }: {
  title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; bodyClassName?: string; icon?: ReactNode
}) {
  return (
    <section className={cx('panel flex min-w-0 flex-col', className)}>
      {(title || actions) && (
        <header className="flex items-start justify-between gap-3 px-4 pt-4 pb-2">
          <div className="min-w-0">
            {title && (
              <h2 className="flex items-center gap-2 text-sm font-semibold text-fg">
                {icon && <span className="text-accent">{icon}</span>}
                {title}
              </h2>
            )}
            {subtitle && <p className="mt-0.5 text-xs text-subtle">{subtitle}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-1.5">{actions}</div>}
        </header>
      )}
      <div className={cx('min-w-0 flex-1 px-4 pb-4', !title && !actions && 'pt-4', bodyClassName)}>{children}</div>
    </section>
  )
}

/* ----------------------------------------------------------------- Buttons */

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success' | 'warning'
const VARIANT: Record<Variant, string> = {
  primary: 'bg-accent-gradient text-white shadow-md shadow-indigo-500/25 hover:brightness-110',
  secondary: 'bg-surface-2 text-fg ring-1 ring-line hover:ring-line-strong hover:bg-elevated',
  ghost: 'text-muted hover:text-fg hover:bg-surface-2',
  danger: 'bg-rose-600 text-white shadow-md shadow-rose-600/25 hover:bg-rose-500',
  success: 'bg-emerald-600 text-white shadow-md shadow-emerald-600/25 hover:bg-emerald-500',
  warning: 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/25 hover:bg-amber-400',
}

export function Button({ variant = 'secondary', size = 'md', icon, loading, className, children, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: 'sm' | 'md'; icon?: ReactNode; loading?: boolean }) {
  return (
    <button
      type="button"
      {...rest}
      disabled={rest.disabled || loading}
      className={cx(
        'inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-all duration-150 active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-50',
        size === 'sm' ? 'h-7 px-2.5 text-xs' : 'h-9 px-3.5 text-sm',
        VARIANT[variant],
        className,
      )}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  )
}

export function IconButton({ label, children, className, active, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; active?: boolean }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      {...rest}
      className={cx(
        'relative grid size-9 place-items-center rounded-lg text-muted transition-colors hover:bg-surface-2 hover:text-fg',
        active && 'bg-surface-2 text-fg',
        className,
      )}
    >
      {children}
    </button>
  )
}

/* ------------------------------------------------------------------- Chips */

export function Chip({ tone = 'neutral', children, dot, className, title, pulse }: { tone?: Tone; children: ReactNode; dot?: boolean; className?: string; title?: string; pulse?: boolean }) {
  return (
    <span title={title} className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset', TONE[tone].chip, className)}>
      {dot && (
        <span className="relative flex size-1.5">
          {pulse && <span className={cx('ping absolute inline-flex size-full rounded-full', TONE[tone].dot)} />}
          <span className={cx('relative inline-flex size-1.5 rounded-full', TONE[tone].dot)} />
        </span>
      )}
      {children}
    </span>
  )
}

export function StateChip({ state, className }: { state: State; className?: string }) {
  const t = useT()
  const running = ['Received', 'Qualified', 'Extracted', 'Enriched', 'Checked', 'Executing'].includes(state)
  return <Chip tone={STATE_TONE[state]} dot pulse={running} className={className}>{t(`enum.${state}`)}</Chip>
}

export function AutonomyChip({ level }: { level: AutonomyLevel | null }) {
  const t = useT()
  if (!level) return <span className="text-xs text-subtle">—</span>
  return <Chip tone={AUTONOMY_TONE[level]}>{t(`enum.${level}`)}</Chip>
}

export function SlaBadge({ status, dueAt, now, closed }: { status: SlaStatus; dueAt: string | null; now: number; closed?: boolean }) {
  const tone = SLA_TONE[status]
  const Icon = status === 'ok' ? CheckCircle2 : status === 'at-risk' ? Clock : AlertTriangle
  let label = status === 'ok' ? 'On track' : status === 'at-risk' ? 'At risk' : 'Breached'
  if (dueAt && !closed) {
    const remaining = (new Date(dueAt).getTime() - now) / 1000
    label = remaining >= 0 ? fmtDuration(remaining) : `−${fmtDuration(-remaining)}`
  }
  return (
    <span className={cx('inline-flex items-center gap-1 whitespace-nowrap text-xs font-medium tabular', TONE[tone].text)} title={`SLA ${status}`}>
      <Icon className="size-3.5" aria-hidden />
      {closed ? (status === 'breached' ? 'Breached' : 'Met') : label}
    </span>
  )
}

/* ---------------------------------------------------------------- Controls */

export function Toggle({ checked, onChange, label, hint, disabled, id }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode; hint?: ReactNode; disabled?: boolean; id?: string }) {
  const autoId = useId()
  const cid = id ?? autoId
  return (
    <div className={cx('flex items-center justify-between gap-3 py-1.5', disabled && 'opacity-50')}>
      <label htmlFor={cid} className="min-w-0 cursor-pointer">
        <span className="block text-sm text-fg">{label}</span>
        {hint && <span className="block text-xs text-subtle">{hint}</span>}
      </label>
      <button
        id={cid}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cx('relative h-6 w-11 shrink-0 rounded-full transition-colors duration-200', checked ? 'bg-accent-gradient' : 'bg-slate-400/40 dark:bg-slate-600/60')}
      >
        <motion.span
          layout
          transition={{ type: 'spring', stiffness: 600, damping: 34 }}
          className={cx('absolute top-0.5 block size-5 rounded-full bg-white shadow', checked ? 'right-0.5' : 'left-0.5')}
        />
      </button>
    </div>
  )
}

export function Slider({ value, min, max, step, onChange, label, format, disabled }: {
  value: number; min: number; max: number; step: number; onChange: (v: number) => void; label: ReactNode; format: (v: number) => string; disabled?: boolean
}) {
  const id = useId()
  const pct = ((value - min) / (max - min)) * 100
  return (
    <div className={cx('py-1.5', disabled && 'opacity-50')}>
      <div className="mb-1.5 flex items-center justify-between">
        <label htmlFor={id} className="text-sm text-fg">{label}</label>
        <span className="rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-xs text-accent tabular">{format(value)}</span>
      </div>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1.5 w-full cursor-pointer appearance-none rounded-full accent-indigo-500"
        style={{ background: `linear-gradient(90deg, #6366f1 0%, #22d3ee ${pct}%, var(--line-strong) ${pct}%)` }}
      />
    </div>
  )
}

export function Segmented<T extends string>({ options, value, onChange, label, size = 'md' }: {
  options: { value: T; label: ReactNode; icon?: ReactNode }[]; value: T; onChange: (v: T) => void; label: string; size?: 'sm' | 'md'
}) {
  const id = useId()
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl bg-surface-2 p-1 ring-1 ring-line">
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(o.value)}
            className={cx('relative flex items-center gap-1.5 rounded-lg font-medium transition-colors', size === 'sm' ? 'px-2 py-1 text-xs' : 'px-3 py-1.5 text-sm', active ? 'text-fg' : 'text-subtle hover:text-fg')}
          >
            {active && <motion.span layoutId={`seg-${id}`} className="absolute inset-0 rounded-lg bg-elevated shadow-sm ring-1 ring-line" transition={{ type: 'spring', stiffness: 500, damping: 36 }} />}
            <span className="relative flex items-center gap-1.5">{o.icon}{o.label}</span>
          </button>
        )
      })}
    </div>
  )
}

export function Tabs<T extends string>({ tabs, value, onChange, label }: {
  tabs: { id: T; label: ReactNode; count?: number | null; icon?: ReactNode }[]; value: T; onChange: (v: T) => void; label: string
}) {
  const id = useId()
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map((tab) => {
        const active = tab.id === value
        return (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            className={cx('relative flex shrink-0 items-center gap-1.5 px-3 py-2.5 text-sm font-medium transition-colors', active ? 'text-fg' : 'text-subtle hover:text-fg')}
          >
            {tab.icon}
            {tab.label}
            {tab.count !== undefined && tab.count !== null && (
              <span className={cx('rounded-full px-1.5 text-[10px] tabular', active ? 'bg-indigo-500/15 text-accent' : 'bg-surface-2 text-subtle')}>{tab.count}</span>
            )}
            {active && <motion.span layoutId={`tab-${id}`} className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-accent-gradient" transition={{ type: 'spring', stiffness: 500, damping: 38 }} />}
          </button>
        )
      })}
    </div>
  )
}

export function Field({ label, children, hint }: { label: ReactNode; children: ReactNode; hint?: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-muted">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-subtle">{hint}</span>}
    </label>
  )
}

/* ----------------------------------------------------------- Feedback/data */

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx('skeleton', className)} aria-hidden />
}

export function SkeletonRows({ rows = 6, className }: { rows?: number; className?: string }) {
  return (
    <div className={cx('space-y-2', className)} role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-9 w-full" />)}
    </div>
  )
}

export function EmptyState({ icon, title, detail, action }: { icon?: ReactNode; title: string; detail?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <div className="grid size-11 place-items-center rounded-2xl bg-surface-2 text-subtle ring-1 ring-line">{icon ?? <Inbox className="size-5" />}</div>
      <p className="text-sm font-medium text-fg">{title}</p>
      {detail && <p className="max-w-sm text-xs text-subtle">{detail}</p>}
      {action}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const t = useT()
  const m = errorMessage(error)
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center" role="alert">
      <div className="grid size-11 place-items-center rounded-2xl bg-rose-500/10 text-rose-500 ring-1 ring-rose-500/20"><ShieldAlert className="size-5" /></div>
      <p className="text-sm font-medium text-fg">{t('common.error')}</p>
      <p className="max-w-md text-xs text-subtle">{m.title}{m.detail ? ` — ${m.detail}` : ''}</p>
      {onRetry && <Button size="sm" icon={<RefreshCw className="size-3.5" />} onClick={onRetry}>{t('common.retry')}</Button>}
    </div>
  )
}

export function ProgressBar({ value, tone = 'accent', className }: { value: number; tone?: Tone; className?: string }) {
  const v = Math.max(0, Math.min(1, value || 0))
  return (
    <div className={cx('h-1.5 w-full overflow-hidden rounded-full bg-slate-400/20', className)} role="progressbar" aria-valuenow={Math.round(v * 100)} aria-valuemin={0} aria-valuemax={100}>
      <motion.div
        className={cx('h-full rounded-full', tone === 'accent' ? 'bg-accent-gradient' : TONE[tone].dot)}
        initial={false}
        animate={{ width: `${v * 100}%` }}
        transition={{ type: 'spring', stiffness: 120, damping: 24 }}
      />
    </div>
  )
}

export function CountUp({ value, format }: { value: number; format: (v: number) => string }) {
  const ref = useRef<HTMLSpanElement>(null)
  const from = useRef(0)
  const fmt = useRef(format)
  const reduce = useReducedMotion()
  useEffect(() => {
    fmt.current = format
    if (ref.current) ref.current.textContent = format(from.current)
  }, [format])
  useEffect(() => {
    const node = ref.current
    if (!node) return
    if (reduce) {
      node.textContent = fmt.current(value)
      from.current = value
      return
    }
    const controls = animate(from.current, value, {
      duration: 0.9,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        from.current = v
        node.textContent = fmt.current(v)
      },
    })
    return () => controls.stop()
  }, [value, reduce])
  return <span ref={ref} className="tabular" />
}

export function Sparkline({ values, tone = 'accent', className }: { values: number[]; tone?: Tone; className?: string }) {
  const id = useId().replace(/:/g, '')
  const w = 120
  const h = 32
  if (values.length < 2) {
    return <svg viewBox={`0 0 ${w} ${h}`} className={className} aria-hidden><line x1="0" x2={w} y1={h - 4} y2={h - 4} stroke="var(--line-strong)" strokeDasharray="3 4" /></svg>
  }
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1
  const pts = values.map((v, i) => [(i / (values.length - 1)) * w, h - 3 - ((v - min) / range) * (h - 8)] as const)
  const line = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const area = `${line} L${w},${h} L0,${h} Z`
  const color = tone === 'accent' ? '#6366f1' : TONE[tone].hex
  return (
    <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className={className} aria-hidden>
      <defs>
        <linearGradient id={`sg-${id}`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity="0.35" />
          <stop offset="1" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill={`url(#sg-${id})`} />
      <motion.path d={line} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.8 }} />
      <circle cx={pts[pts.length - 1][0]} cy={pts[pts.length - 1][1]} r="2.4" fill={color} />
    </svg>
  )
}

export function Gauge({ value, size = 44, label }: { value: number | null; size?: number; label?: string }) {
  if (value === null || value === undefined) return <span className="text-xs text-subtle">—</span>
  const v = Math.max(0, Math.min(1, value))
  const r = size / 2 - 4
  const c = Math.PI * r
  const tone: Tone = v >= 0.85 ? 'success' : v >= 0.6 ? 'warning' : 'danger'
  return (
    <div className="relative inline-flex flex-col items-center" title={label ?? `Confidence ${Math.round(v * 100)}%`} aria-label={label ?? `Confidence ${Math.round(v * 100)}%`}>
      <svg width={size} height={size / 2 + 4} viewBox={`0 0 ${size} ${size / 2 + 4}`}>
        <path d={`M4,${size / 2} A${r},${r} 0 0 1 ${size - 4},${size / 2}`} fill="none" stroke="var(--line-strong)" strokeWidth="4" strokeLinecap="round" />
        <motion.path
          d={`M4,${size / 2} A${r},${r} 0 0 1 ${size - 4},${size / 2}`}
          fill="none" stroke={TONE[tone].hex} strokeWidth="4" strokeLinecap="round"
          strokeDasharray={c}
          initial={{ strokeDashoffset: c }}
          animate={{ strokeDashoffset: c * (1 - v) }}
          transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
        />
      </svg>
      <span className="-mt-2 text-[10px] font-semibold text-fg tabular">{Math.round(v * 100)}%</span>
    </div>
  )
}

export function Ring({ value, size = 40, tone = 'accent', children }: { value: number; size?: number; tone?: Tone; children?: ReactNode }) {
  const v = Math.max(0, Math.min(1, value))
  const r = size / 2 - 3
  const c = 2 * Math.PI * r
  const color = tone === 'accent' ? '#6366f1' : TONE[tone].hex
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--line-strong)" strokeWidth="3" />
        <motion.circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="3" strokeLinecap="round" strokeDasharray={c} initial={false} animate={{ strokeDashoffset: c * (1 - v) }} transition={{ duration: 0.6 }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-[10px] font-semibold tabular">{children}</div>
    </div>
  )
}

export function KeyValue({ items, cols = 2 }: { items: { k: ReactNode; v: ReactNode }[]; cols?: 1 | 2 | 3 }) {
  return (
    <dl className={cx('grid gap-x-4 gap-y-2.5', cols === 1 ? 'grid-cols-1' : cols === 2 ? 'grid-cols-2' : 'grid-cols-3')}>
      {items.map((it, i) => (
        <div key={i} className="min-w-0">
          <dt className="text-[11px] uppercase tracking-wide text-subtle">{it.k}</dt>
          <dd className="truncate text-sm text-fg">{it.v}</dd>
        </div>
      ))}
    </dl>
  )
}
