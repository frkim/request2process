import { useCallback, useMemo, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { motion, AnimatePresence } from 'motion/react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import {
  Activity, AlarmClock, ArrowDownRight, ArrowUpRight, Bell, Bot, Clock, Coins, Gauge as GaugeIcon, Hourglass, Inbox, Mail, Database,
  Plane, ShieldAlert, Sparkles, Timer, UserCheck, Workflow,
} from 'lucide-react'
import { useLive } from '../store/live'
import { useT, useLang } from '../i18n'
import { Chip, CountUp, EmptyState, PageHeader, Panel, SlaBadge, Sparkline, StateChip, Skeleton } from '../components/ui'
import { ProcessFlow } from '../components/ProcessFlow'
import { cx, fmtCompactMoney, fmtDuration, fmtMoney, fmtNumber, fmtPct, fmtRelative, fmtTime, humanize, toRatio } from '../utils/format'
import { useNow } from '../utils/hooks'
import { fadeUp, staggerContainer } from '../utils/motion'
import { TONE, type Tone } from '../utils/meta'
import type { Kpis } from '../api/types'
import type { ActivityItem } from '../store/live'

const PALETTE = ['#6366f1', '#22d3ee', '#8b5cf6', '#10b981', '#f59e0b', '#f43f5e', '#0ea5e9', '#a3e635']

interface TileDef {
  key: string
  label: string
  icon: ReactNode
  value: (k: Kpis) => number
  format: (v: number) => string
  sub?: (k: Kpis) => ReactNode
  good: 'up' | 'down' | 'none'
  tone: Tone
}

function KpiTile({ def, kpis, history }: { def: TileDef; kpis: Kpis; history: Kpis[] }) {
  const values = history.map(def.value)
  const current = def.value(kpis)
  const first = values.length > 1 ? values[0] : null
  const delta = first === null ? null : current - first
  const better = delta === null || delta === 0 || def.good === 'none' ? null : (delta > 0) === (def.good === 'up')
  return (
    <motion.div variants={fadeUp} className="panel group relative overflow-hidden p-4">
      <div className="pointer-events-none absolute -top-10 -right-10 size-28 rounded-full opacity-20 blur-2xl transition-opacity group-hover:opacity-40" style={{ background: TONE[def.tone].hex }} />
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted">{def.label}</span>
        <span className={cx('grid size-7 place-items-center rounded-lg', TONE[def.tone].soft, TONE[def.tone].text)}>{def.icon}</span>
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight text-fg"><CountUp value={current} format={def.format} /></div>
      <div className="mt-1 flex items-end justify-between gap-2">
        <div className="min-w-0 flex-1 text-[11px] text-subtle">
          {delta !== null && delta !== 0 ? (
            <span className={cx('inline-flex items-center gap-0.5 font-medium', better ? 'text-emerald-600 dark:text-emerald-400' : better === false ? 'text-rose-600 dark:text-rose-400' : 'text-subtle')}>
              {delta > 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
              {def.format(Math.abs(delta))}
            </span>
          ) : <span>—</span>}
          {def.sub && <span className="block truncate" title={String(def.sub(kpis))}>{def.sub(kpis)}</span>}
        </div>
        <Sparkline values={values} tone={def.tone} className="h-7 w-20 shrink-0" />
      </div>
    </motion.div>
  )
}

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: { name: string; value: number; color: string }[]; label?: string }) {
  if (!active || !payload?.length) return null
  return (
    <div className="panel-solid px-3 py-2 text-xs">
      {label && <div className="mb-1 font-medium text-fg">{label}</div>}
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2 text-muted">
          <span className="size-2 rounded-full" style={{ background: p.color }} />
          <span className="capitalize">{p.name}</span>
          <span className="ml-auto font-semibold text-fg tabular">{p.value}</span>
        </div>
      ))}
    </div>
  )
}

function ActivityIcon({ kind }: { kind: ActivityItem['kind'] }) {
  const cls = 'size-3.5'
  switch (kind) {
    case 'transition': return <Workflow className={cls} />
    case 'step': return <Bot className={cls} />
    case 'alert': return <Bell className={cls} />
    case 'mail': return <Mail className={cls} />
    case 'estate': return <Database className={cls} />
    case 'new': return <Inbox className={cls} />
    default: return <Sparkles className={cls} />
  }
}

export default function Overview() {
  const t = useT()
  const lang = useLang()
  const kpis = useLive((s) => s.kpis)
  const history = useLive((s) => s.kpiHistory)
  const alerts = useLive((s) => s.alerts)
  const activity = useLive((s) => s.activity)
  const requests = useLive((s) => s.requests)
  const now = useNow(1000)

  const pct = useCallback((v: number) => fmtPct(v, lang, 0), [lang])
  const tiles: TileDef[] = useMemo(() => [
    { key: 'touchless', label: t('kpi.touchless'), icon: <Sparkles className="size-4" />, value: (k) => toRatio(k.touchlessRate), format: pct, good: 'up', tone: 'success' },
    { key: 'median', label: t('kpi.median'), icon: <Timer className="size-4" />, value: (k) => k.medianProcessingSeconds, format: fmtDuration, good: 'down', tone: 'info' },
    { key: 'blocked', label: t('kpi.blocked'), icon: <ShieldAlert className="size-4" />, value: (k) => k.blockedRequests, format: (v) => fmtNumber(v, lang), sub: (k) => `${fmtCompactMoney(k.blockedValue, lang)} ${t('kpi.blockedValue')}`, good: 'down', tone: 'danger' },
    { key: 'escalation', label: t('kpi.escalation'), icon: <AlarmClock className="size-4" />, value: (k) => toRatio(k.escalationRate), format: pct, good: 'down', tone: 'warning' },
    { key: 'inflight', label: t('kpi.inFlight'), icon: <Activity className="size-4" />, value: (k) => k.inFlight, format: (v) => fmtNumber(v, lang), good: 'none', tone: 'accent' },
    { key: 'awaiting', label: t('kpi.awaiting'), icon: <UserCheck className="size-4" />, value: (k) => k.awaitingApproval, format: (v) => fmtNumber(v, lang), good: 'down', tone: 'waiting' },
    { key: 'autonomous', label: t('kpi.autonomous'), icon: <Plane className="size-4" />, value: (k) => toRatio(k.autonomousAnswerRate), format: pct, good: 'up', tone: 'success' },
    { key: 'cost', label: t('kpi.cost'), icon: <Coins className="size-4" />, value: (k) => k.costPerRequestEur, format: (v) => fmtMoney(v, lang, 3), good: 'down', tone: 'info' },
    { key: 'hours', label: t('kpi.hours'), icon: <Hourglass className="size-4" />, value: (k) => k.hoursSaved, format: (v) => `${fmtNumber(v, lang, 1)} h`, sub: (k) => `${fmtCompactMoney(k.valueProtectedEur, lang)} ${t('kpi.valueProtected')}`, good: 'up', tone: 'accent' },
    { key: 'today', label: t('kpi.today'), icon: <GaugeIcon className="size-4" />, value: (k) => k.requestsToday, format: (v) => fmtNumber(v, lang), good: 'none', tone: 'info' },
  ], [t, lang, pct])

  const throughput = useMemo(() => (kpis?.throughput ?? []).map((b) => ({ ...b, label: fmtTime(b.t, lang, false) })), [kpis, lang])
  const byType = useMemo(() => Object.entries(kpis?.byType ?? {}).filter(([, v]) => (v ?? 0) > 0).map(([k, v]) => ({ name: t(`enum.${k}`), value: v ?? 0 })).sort((a, b) => b.value - a.value), [kpis, t])
  const byChannel = useMemo(() => Object.entries(kpis?.byChannel ?? {}).map(([k, v]) => ({ name: humanize(k), value: v ?? 0 })).sort((a, b) => b.value - a.value), [kpis])
  const openAlerts = alerts.filter((a) => !a.acknowledged).slice(0, 6)
  const sla = useMemo(() => Object.values(requests)
    .filter((r) => r.slaStatus !== 'ok' && r.state !== 'Closed' && r.state !== 'Rejected')
    .sort((a, b) => (a.slaStatus === 'breached' ? -1 : 1) - (b.slaStatus === 'breached' ? -1 : 1) || (a.slaDueAt ?? '').localeCompare(b.slaDueAt ?? ''))
    .slice(0, 8), [requests])

  return (
    <div>
      <PageHeader title={t('overview.title')} subtitle={t('overview.subtitle')} icon={<Activity className="size-5" />} />

      {kpis ? (
        <motion.div variants={staggerContainer} initial="hidden" animate="show" className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
          {tiles.map((d) => <KpiTile key={d.key} def={d} kpis={kpis} history={history} />)}
        </motion.div>
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
          {Array.from({ length: 10 }, (_, i) => <Skeleton key={i} className="h-[118px] rounded-2xl" />)}
        </div>
      )}

      <Panel className="mt-4" title={t('overview.flow')} subtitle={t('overview.flowHint')} icon={<Workflow className="size-4" />}
        actions={<Chip tone="success" dot pulse>{fmtNumber(kpis?.inFlight ?? 0, lang)} {t('kpi.inFlight').toLowerCase()}</Chip>}>
        <ProcessFlow />
      </Panel>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Panel className="xl:col-span-2" title={t('overview.throughput')} subtitle={t('overview.throughputHint')} icon={<Activity className="size-4" />}>
          <div className="h-64">
            {throughput.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={throughput} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="tp-r" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#6366f1" stopOpacity={0.45} /><stop offset="1" stopColor="#6366f1" stopOpacity={0} /></linearGradient>
                    <linearGradient id="tp-c" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#22d3ee" stopOpacity={0.4} /><stop offset="1" stopColor="#22d3ee" stopOpacity={0} /></linearGradient>
                  </defs>
                  <CartesianGrid stroke="var(--line)" vertical={false} />
                  <XAxis dataKey="label" tick={{ fill: 'var(--subtle)', fontSize: 11 }} tickLine={false} axisLine={false} interval="preserveStartEnd" minTickGap={24} />
                  <YAxis tick={{ fill: 'var(--subtle)', fontSize: 11 }} tickLine={false} axisLine={false} allowDecimals={false} />
                  <Tooltip content={<ChartTooltip />} />
                  <Area type="monotone" dataKey="received" stroke="#6366f1" strokeWidth={2} fill="url(#tp-r)" animationDuration={700} />
                  <Area type="monotone" dataKey="completed" stroke="#22d3ee" strokeWidth={2} fill="url(#tp-c)" animationDuration={900} />
                </AreaChart>
              </ResponsiveContainer>
            ) : <Skeleton className="h-full" />}
          </div>
        </Panel>

        <Panel title={t('overview.byType')} subtitle={t('overview.byChannel')} icon={<GaugeIcon className="size-4" />}>
          <div className="flex items-center gap-3">
            <div className="h-36 w-36 shrink-0">
              {byType.length > 0 && (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={byType} dataKey="value" nameKey="name" innerRadius={42} outerRadius={64} paddingAngle={2} stroke="none" animationDuration={800}>
                      {byType.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                    </Pie>
                    <Tooltip content={<ChartTooltip />} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
            <ul className="min-w-0 flex-1 space-y-1">
              {byType.slice(0, 7).map((d, i) => (
                <li key={d.name} className="flex items-center gap-2 text-xs">
                  <span className="size-2 shrink-0 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
                  <span className="min-w-0 flex-1 truncate text-muted">{d.name}</span>
                  <span className="font-semibold tabular">{d.value}</span>
                </li>
              ))}
              {byType.length === 0 && <li className="text-xs text-subtle">{t('common.empty')}</li>}
            </ul>
          </div>
          <div className="mt-3 h-28">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byChannel} layout="vertical" margin={{ top: 0, right: 8, left: 0, bottom: 0 }}>
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="name" width={56} tick={{ fill: 'var(--muted)', fontSize: 11 }} tickLine={false} axisLine={false} />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: 'rgb(99 102 241 / 0.06)' }} />
                <Bar dataKey="value" radius={[0, 6, 6, 0]} barSize={10} animationDuration={800}>
                  {byChannel.map((_, i) => <Cell key={i} fill={PALETTE[(i + 1) % PALETTE.length]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Panel title={t('overview.activity')} icon={<Sparkles className="size-4" />} actions={<Chip tone="success" dot pulse>{t('top.live')}</Chip>} bodyClassName="max-h-[420px] overflow-y-auto">
          {activity.length === 0 ? <EmptyState icon={<Activity className="size-5" />} title={t('common.empty')} detail="Events from the SSE stream appear here." /> : (
            <ul className="space-y-1">
              <AnimatePresence initial={false}>
                {activity.slice(0, 40).map((a) => (
                  <motion.li key={a.id} layout initial={{ opacity: 0, x: -12, height: 0 }} animate={{ opacity: 1, x: 0, height: 'auto' }} exit={{ opacity: 0 }} transition={{ type: 'spring', stiffness: 400, damping: 34 }}>
                    <div className="flex items-start gap-2.5 rounded-lg px-1.5 py-1.5 hover:bg-surface-2">
                      <span className={cx('mt-0.5 grid size-6 shrink-0 place-items-center rounded-md', TONE[a.tone].soft, TONE[a.tone].text)}><ActivityIcon kind={a.kind} /></span>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          {a.requestId ? <Link to={`/requests/${a.requestId}`} className="truncate text-xs font-medium text-fg hover:text-accent">{a.title}</Link> : <span className="truncate text-xs font-medium text-fg">{a.title}</span>}
                          <span className="ml-auto shrink-0 text-[10px] text-subtle tabular">{fmtTime(a.at, lang)}</span>
                        </div>
                        {a.detail && <p className="truncate text-[11px] text-subtle">{a.detail}</p>}
                      </div>
                    </div>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          )}
        </Panel>

        <Panel title={t('overview.alerts')} icon={<Bell className="size-4" />} actions={<Chip tone={openAlerts.length ? 'warning' : 'success'}>{alerts.filter((a) => !a.acknowledged).length}</Chip>}>
          {openAlerts.length === 0 ? <EmptyState icon={<Bell className="size-5" />} title={t('top.noAlerts')} /> : (
            <motion.ul variants={staggerContainer} initial="hidden" animate="show" className="space-y-2">
              {openAlerts.map((a) => (
                <motion.li key={a.alertId} variants={fadeUp} className={cx('rounded-xl border p-3', a.severity === 'critical' ? 'border-rose-500/30 bg-rose-500/5' : a.severity === 'warning' ? 'border-amber-500/30 bg-amber-500/5' : 'border-line bg-surface-2')}>
                  <div className="flex items-center gap-2">
                    <Chip tone={a.severity === 'critical' ? 'danger' : a.severity === 'warning' ? 'warning' : 'info'}>{humanize(a.type)}</Chip>
                    <span className="ml-auto text-[10px] text-subtle">{fmtRelative(a.raisedAt, now, lang)}</span>
                  </div>
                  <p className="mt-1.5 text-sm font-medium">{a.title}</p>
                  <p className="line-clamp-2 text-xs text-muted">{a.detail}</p>
                  {a.requestId && <Link to={`/requests/${a.requestId}`} className="mt-1 inline-block font-mono text-[11px] text-accent hover:underline">{a.requestId} →</Link>}
                </motion.li>
              ))}
            </motion.ul>
          )}
        </Panel>

        <Panel title={t('overview.sla')} icon={<Clock className="size-4" />} actions={<Link to="/requests?slaStatus=at-risk" className="text-xs text-accent hover:underline">{t('common.viewAll')}</Link>}>
          {sla.length === 0 ? <EmptyState icon={<Clock className="size-5" />} title={t('overview.slaNone')} /> : (
            <ul className="divide-y divide-line">
              {sla.map((r) => (
                <li key={r.requestId}>
                  <Link to={`/requests/${r.requestId}`} className="flex items-center gap-3 py-2 hover:bg-surface-2">
                    <div className="min-w-0 flex-1">
                      <p className="font-mono text-[11px] text-accent">{r.requestId}</p>
                      <p className="truncate text-xs text-fg">{r.requester.displayName || r.requester.name} · {r.subject}</p>
                    </div>
                    <StateChip state={r.state} />
                    <SlaBadge status={r.slaStatus} dueAt={r.slaDueAt} now={now} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>
    </div>
  )
}
