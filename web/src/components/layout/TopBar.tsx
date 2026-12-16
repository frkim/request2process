import { useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { Bell, BellRing, Bot, Cpu, Menu, Monitor, Moon, Search, ShieldCheck, Sun, UserRound } from 'lucide-react'
import { useLive } from '../../store/live'
import { useUi } from '../../store/ui'
import { useT, useLang } from '../../i18n'
import { useClickOutside, useNow } from '../../utils/hooks'
import { cx, fmtRelative } from '../../utils/format'
import { Chip, IconButton, StateChip } from '../ui'
import { endpoints } from '../../api/endpoints'
import { errorMessage } from '../../api/client'
import { toast } from '../../store/live'

export function LogoMark({ size = 32 }: { size?: number }) {
  return (
    <div className="logo-mark relative grid shrink-0 place-items-center rounded-xl shadow-lg shadow-indigo-500/30" style={{ width: size, height: size }}>
      <svg viewBox="0 0 32 32" className="size-[70%]" aria-hidden>
        <path d="M6 21 L13 11 L18 18 L26 8" stroke="white" strokeWidth="3" fill="none" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="26" cy="8" r="2.6" fill="white" />
      </svg>
    </div>
  )
}

function ConnectionPill() {
  const t = useT()
  const conn = useLive((s) => s.conn)
  const tone = conn === 'live' ? 'success' : conn === 'connecting' ? 'info' : 'warning'
  const label = conn === 'live' ? t('top.live') : conn === 'connecting' ? t('top.connecting') : t('top.reconnecting')
  return (
    <div role="status" aria-live="polite">
      <Chip tone={tone} dot pulse className="h-7 px-2.5 text-xs">{label}</Chip>
    </div>
  )
}

function FoundryChip() {
  const t = useT()
  const health = useLive((s) => s.health)
  const settings = useLive((s) => s.settings)
  const llmOn = settings?.llmEnabled ?? true
  if (!health) return null
  const f = health.foundry
  const connected = f.enabled && f.connected && llmOn
  const model = f.models?.standard ?? f.models?.small ?? Object.values(f.models ?? {})[0] ?? 'model'
  return (
    <span
      title={connected ? `${f.endpoint ?? ''}${f.project ? `\n${f.project}` : ''}` : 'LLM disabled — deterministic fallbacks'}
      className={cx('hidden h-7 items-center gap-1.5 rounded-full px-2.5 text-xs font-medium ring-1 ring-inset lg:inline-flex',
        connected ? 'bg-indigo-500/10 text-indigo-700 ring-indigo-500/25 dark:text-indigo-300' : 'bg-slate-500/10 text-muted ring-line')}
    >
      {connected ? <Cpu className="size-3.5" aria-hidden /> : <Bot className="size-3.5" aria-hidden />}
      {connected ? `Foundry · ${model}` : t('top.deterministic')}
      {health.contentSafety?.enabled && health.contentSafety.connected && <ShieldCheck className="size-3.5 text-emerald-500" aria-label="Prompt Shields connected" />}
    </span>
  )
}

function ThemeToggle() {
  const t = useT()
  const theme = useUi((s) => s.theme)
  const cycle = useUi((s) => s.cycleTheme)
  const Icon = theme === 'light' ? Sun : theme === 'dark' ? Moon : Monitor
  const label = `${t('top.theme')}: ${t(`theme.${theme}`)}`
  return (
    <IconButton label={label} onClick={cycle} className="overflow-hidden">
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={theme}
          initial={{ rotate: -90, scale: 0.4, opacity: 0 }}
          animate={{ rotate: 0, scale: 1, opacity: 1 }}
          exit={{ rotate: 90, scale: 0.4, opacity: 0 }}
          transition={{ type: 'spring', stiffness: 500, damping: 28 }}
          className="grid place-items-center"
        >
          <Icon className="size-[18px]" />
        </motion.span>
      </AnimatePresence>
    </IconButton>
  )
}

function AlertsBell() {
  const t = useT()
  const lang = useLang()
  const alerts = useLive((s) => s.alerts)
  const open = alerts.filter((a) => !a.acknowledged)
  const [show, setShow] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const now = useNow(15000)
  useClickOutside(ref, show, () => setShow(false))
  const critical = open.some((a) => a.severity === 'critical')
  const ack = async (id: string) => {
    try {
      const a = await endpoints.ackAlert(id)
      useLive.getState().upsertAlert(a, false)
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    }
  }
  return (
    <div className="relative" ref={ref}>
      <IconButton label={`${t('top.alerts')} (${open.length})`} onClick={() => setShow((v) => !v)} active={show} aria-expanded={show} aria-haspopup="dialog">
        {open.length > 0 ? <BellRing className={cx('size-[18px]', critical && 'text-rose-500')} /> : <Bell className="size-[18px]" />}
        <AnimatePresence>
          {open.length > 0 && (
            <motion.span
              key={open.length}
              initial={{ scale: 0.4, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.4, opacity: 0 }}
              className={cx('absolute -top-0.5 -right-0.5 grid h-4 min-w-4 place-items-center rounded-full px-1 text-[10px] font-bold text-white tabular', critical ? 'bg-rose-500' : 'bg-amber-500')}
            >
              {open.length}
            </motion.span>
          )}
        </AnimatePresence>
      </IconButton>
      <AnimatePresence>
        {show && (
          <motion.div
            role="dialog"
            aria-label={t('top.alerts')}
            initial={{ opacity: 0, y: -6, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.97 }}
            transition={{ type: 'spring', stiffness: 500, damping: 34 }}
            className="panel-solid absolute right-0 z-50 mt-2 w-[380px] origin-top-right overflow-hidden"
          >
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <span className="text-sm font-semibold">{t('top.alerts')}</span>
              <Chip tone={open.length ? 'warning' : 'success'}>{open.length}</Chip>
            </div>
            <ul className="max-h-[420px] overflow-y-auto">
              {open.length === 0 && <li className="px-4 py-8 text-center text-sm text-subtle">{t('top.noAlerts')}</li>}
              {open.slice(0, 30).map((a) => (
                <li key={a.alertId} className="border-b border-line px-4 py-3 last:border-0">
                  <div className="flex items-start gap-2">
                    <span className={cx('mt-1.5 size-2 shrink-0 rounded-full', a.severity === 'critical' ? 'bg-rose-500' : a.severity === 'warning' ? 'bg-amber-500' : 'bg-sky-500')} />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-fg">{a.title}</p>
                      <p className="line-clamp-2 text-xs text-muted">{a.detail}</p>
                      <div className="mt-1.5 flex items-center gap-2 text-[11px] text-subtle">
                        <span>{fmtRelative(a.raisedAt, now, lang)}</span>
                        {a.requestId && <Link to={`/requests/${a.requestId}`} onClick={() => setShow(false)} className="font-mono text-accent hover:underline">{a.requestId}</Link>}
                      </div>
                    </div>
                    <button type="button" onClick={() => void ack(a.alertId)} className="rounded-md px-2 py-1 text-[11px] font-medium text-accent hover:bg-indigo-500/10">{t('top.ack')}</button>
                  </div>
                </li>
              ))}
            </ul>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function GlobalSearch() {
  const t = useT()
  const navigate = useNavigate()
  const requests = useLive((s) => s.requests)
  const [q, setQ] = useState('')
  const [focus, setFocus] = useState(false)
  const [active, setActive] = useState(0)
  const ref = useRef<HTMLDivElement>(null)
  useClickOutside(ref, focus, () => setFocus(false))
  const matches = useMemo(() => {
    const s = q.trim().toLowerCase()
    if (!s) return []
    return Object.values(requests)
      .filter((r) => r.requestId.toLowerCase().includes(s) || r.subject.toLowerCase().includes(s)
        || r.requester.name.toLowerCase().includes(s) || r.requester.displayName.toLowerCase().includes(s)
        || (r.sorReference ?? '').toLowerCase().includes(s) || (r.requester.partyId ?? '').toLowerCase().includes(s))
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      .slice(0, 7)
  }, [q, requests])
  const go = (id?: string) => {
    if (id) navigate(`/requests/${id}`)
    else if (q.trim()) navigate(`/requests?q=${encodeURIComponent(q.trim())}`)
    setFocus(false)
    setQ('')
  }
  return (
    <div ref={ref} className="relative hidden w-full max-w-md md:block">
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle" aria-hidden />
      <input
        type="search"
        value={q}
        onChange={(e) => { setQ(e.target.value); setActive(0); setFocus(true) }}
        onFocus={() => setFocus(true)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, matches.length - 1)) }
          if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)) }
          if (e.key === 'Enter') go(matches[active]?.requestId)
        }}
        placeholder={t('top.search')}
        aria-label={t('common.search')}
        className="input h-9 pl-9"
      />
      <AnimatePresence>
        {focus && matches.length > 0 && (
          <motion.ul
            initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }}
            className="panel-solid absolute z-50 mt-1.5 w-full overflow-hidden py-1"
            role="listbox"
          >
            {matches.map((r, i) => (
              <li key={r.requestId} role="option" aria-selected={i === active}>
                <button type="button" onMouseEnter={() => setActive(i)} onClick={() => go(r.requestId)}
                  className={cx('flex w-full items-center gap-3 px-3 py-2 text-left', i === active && 'bg-indigo-500/10')}>
                  <span className="font-mono text-xs text-accent">{r.requestId}</span>
                  <span className="min-w-0 flex-1 truncate text-sm">{r.requester.displayName || r.requester.name} · <span className="text-muted">{r.subject}</span></span>
                  <StateChip state={r.state} />
                </button>
              </li>
            ))}
          </motion.ul>
        )}
      </AnimatePresence>
    </div>
  )
}

export function TopBar() {
  const t = useT()
  const setSettingsOpen = useUi((s) => s.setSettingsOpen)
  const role = useUi((s) => s.role)
  const user = useUi((s) => s.user)
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-[color-mix(in_srgb,var(--bg)_72%,transparent)] backdrop-blur-xl">
      <div className="flex h-14 items-center gap-3 px-3 sm:px-4">
        <IconButton label={t('top.settings')} onClick={() => setSettingsOpen(true)}><Menu className="size-5" /></IconButton>
        <Link to="/" className="flex items-center gap-2.5 rounded-lg pr-2">
          <LogoMark />
          <div className="hidden leading-tight sm:block">
            <div className="text-sm font-semibold tracking-tight">Request2Process <span className="text-subtle">·</span> <span className="text-gradient">{t('app.tagline')}</span></div>
            <div className="text-[10px] uppercase tracking-[0.18em] text-subtle">Agentic operations</div>
          </div>
        </Link>
        <div className="flex flex-1 justify-center px-2"><GlobalSearch /></div>
        <div className="flex items-center gap-1.5">
          <ConnectionPill />
          <FoundryChip />
          <a
            href="https://github.com/frkim/request2process"
            target="_blank"
            rel="noreferrer"
            aria-label="View repository on GitHub"
            title="View repository on GitHub"
            className="grid size-9 place-items-center rounded-lg text-muted transition-colors hover:bg-surface-2 hover:text-fg"
          >
            <svg viewBox="0 0 24 24" className="size-[18px]" fill="currentColor" aria-hidden>
              <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.387.6.111.82-.261.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61-.546-1.387-1.333-1.756-1.333-1.756-1.09-.745.083-.729.083-.729 1.205.084 1.84 1.237 1.84 1.237 1.07 1.834 2.807 1.304 3.492.997.108-.775.418-1.305.762-1.605-2.665-.3-5.467-1.334-5.467-5.931 0-1.31.469-2.381 1.236-3.221-.124-.303-.536-1.524.117-3.176 0 0 1.008-.322 3.3 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.29-1.552 3.297-1.23 3.297-1.23.655 1.652.243 2.873.12 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.628-5.479 5.921.43.372.823 1.102.823 2.222 0 1.604-.015 2.896-.015 3.286 0 .319.216.694.825.576C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
            </svg>
          </a>
          <AlertsBell />
          <ThemeToggle />
          <button type="button" onClick={() => setSettingsOpen(true)} title={user}
            className="ml-1 hidden items-center gap-1.5 rounded-full bg-surface-2 py-1 pr-2.5 pl-1 text-xs font-medium ring-1 ring-line hover:ring-line-strong sm:flex">
            <span className="grid size-6 place-items-center rounded-full bg-accent-gradient text-white"><UserRound className="size-3.5" /></span>
            <span className="capitalize">{role}</span>
          </button>
        </div>
      </div>
    </header>
  )
}
