import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis } from 'recharts'
import { Activity, Bot, Brain, Cloud, Coins, Gauge, ShieldCheck, Siren, Wrench } from 'lucide-react'
import { endpoints } from '../api/endpoints'
import type { AgentInfo } from '../api/types'
import { useT, useLang } from '../i18n'
import { Chip, EmptyState, ErrorState, PageHeader, Skeleton } from '../components/ui'
import { cx, fmtMoney, fmtMs, fmtNumber, fmtPct, fmtRelative, humanize, toRatio } from '../utils/format'
import { useNow } from '../utils/hooks'
import { fadeUp, staggerContainer } from '../utils/motion'

const HEALTH = { healthy: 'bg-emerald-500', degraded: 'bg-amber-500', down: 'bg-rose-500' } as const
const AUTONOMY_TONE = { read_only: 'info', propose_only: 'accent', write: 'warning' } as const

function AgentCard({ a, now }: { a: AgentInfo; now: number }) {
  const lang = useLang()
  const err = toRatio(a.errorRate)
  const data = [{ name: 'avg', v: a.avgLatencyMs }, { name: 'p95', v: a.p95LatencyMs }]
  return (
    <motion.article variants={fadeUp} layout className="panel group relative overflow-hidden p-4">
      <div className="pointer-events-none absolute -top-12 -right-12 size-32 rounded-full bg-indigo-500/10 blur-2xl transition-opacity group-hover:bg-cyan-500/15" />
      <div className="flex items-start gap-3">
        <div className="relative grid size-10 shrink-0 place-items-center rounded-xl bg-accent-gradient text-white shadow-md shadow-indigo-500/20">
          <Bot className="size-5" />
          <span className={cx('absolute -right-0.5 -bottom-0.5 size-3 rounded-full ring-2 ring-[var(--elevated)]', HEALTH[a.health])}>
            {a.health !== 'healthy' && <span className={cx('ping absolute inset-0 rounded-full', HEALTH[a.health])} />}
          </span>
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-sm font-semibold">{a.name}</h3>
          <p className="line-clamp-2 text-xs text-muted">{a.role}</p>
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <Chip tone={a.modelTier === 'reasoning' ? 'waiting' : a.modelTier === 'rules' ? 'neutral' : 'accent'}><Brain className="size-3" />{a.modelTier}</Chip>
        {a.model && <Chip tone="neutral" className="font-mono">{a.model}</Chip>}
        {a.hostedAgent && <Chip tone="accent" className="font-mono" title="Microsoft Foundry hosted agent"><Cloud className="size-3" />{a.hostedAgent}</Chip>}
        <Chip tone={AUTONOMY_TONE[a.autonomy]}><ShieldCheck className="size-3" />{humanize(a.autonomy)}</Chip>
        <span className="ml-auto font-mono text-[10px] text-subtle">v{a.manifestVersion}</span>
      </div>
      <div className="mt-3 grid grid-cols-4 gap-2 text-center">
        <div className="rounded-lg bg-surface-2 py-1.5"><p className="text-[10px] text-subtle">Calls</p><p className="text-sm font-semibold tabular">{fmtNumber(a.calls, lang)}</p></div>
        <div className="rounded-lg bg-surface-2 py-1.5"><p className="text-[10px] text-subtle">Errors</p><p className={cx('text-sm font-semibold tabular', err > 0.05 ? 'text-rose-500' : err > 0.01 ? 'text-amber-500' : '')}>{fmtPct(err, lang, 1)}</p></div>
        <div className="rounded-lg bg-surface-2 py-1.5"><p className="text-[10px] text-subtle">p95</p><p className="text-sm font-semibold tabular">{fmtMs(a.p95LatencyMs)}</p></div>
        <div className="rounded-lg bg-surface-2 py-1.5"><p className="text-[10px] text-subtle">Cost</p><p className="text-sm font-semibold tabular">{fmtMoney(a.costEur, lang, 2)}</p></div>
      </div>
      <div className="mt-3 flex items-end gap-3">
        <div className="h-14 flex-1">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ top: 0, right: 0, left: 0, bottom: 0 }}>
              <XAxis type="number" hide />
              <Tooltip cursor={false} contentStyle={{ background: 'var(--tooltip-bg)', border: '1px solid var(--line)', borderRadius: 8, fontSize: 11 }} formatter={(v) => fmtMs(Number(v))} />
              <Bar dataKey="v" radius={[0, 4, 4, 0]} barSize={8} fill="#6366f1" animationDuration={700} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="text-right text-[10px] text-subtle">
          <p>avg {fmtMs(a.avgLatencyMs)}</p>
          <p className="flex items-center justify-end gap-1"><Siren className="size-3" />{a.escalations} escalations</p>
        </div>
      </div>
      <div className="mt-2 h-1 overflow-hidden rounded-full bg-slate-400/20" title={`Error rate ${fmtPct(err, lang, 1)}`}>
        <motion.div className={cx('h-full rounded-full', err > 0.05 ? 'bg-rose-500' : err > 0.01 ? 'bg-amber-500' : 'bg-emerald-500')} initial={{ width: 0 }} animate={{ width: `${Math.max(2, Math.min(100, err * 100 * 5))}%` }} />
      </div>
      {a.tools.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          <Wrench className="mt-0.5 size-3 text-subtle" />
          {a.tools.slice(0, 8).map((tool) => <span key={tool} className="rounded-md bg-surface-2 px-1.5 py-0.5 font-mono text-[10px] text-muted ring-1 ring-line">{tool}</span>)}
          {a.tools.length > 8 && <span className="text-[10px] text-subtle">+{a.tools.length - 8}</span>}
        </div>
      )}
      <div className="mt-3 flex items-center justify-between text-[11px] text-subtle">
        <span>{a.lastActiveAt ? `active ${fmtRelative(a.lastActiveAt, now, lang)}` : 'idle'}</span>
        <span className="flex gap-3">
          <Link to="/requests" className="text-accent hover:underline">Requests</Link>
          <Link to="/audit" className="text-accent hover:underline">Audit</Link>
        </span>
      </div>
    </motion.article>
  )
}

export default function Agents() {
  const t = useT()
  const lang = useLang()
  const now = useNow(10000)
  const q = useQuery({ queryKey: ['agents'], queryFn: endpoints.agents, refetchInterval: 8000 })
  const items = q.data?.items ?? []
  const totals = items.reduce((acc, a) => ({ calls: acc.calls + a.calls, cost: acc.cost + a.costEur, errors: acc.errors + a.errors, esc: acc.esc + a.escalations }), { calls: 0, cost: 0, errors: 0, esc: 0 })
  const degraded = items.filter((a) => a.health !== 'healthy').length
  return (
    <div>
      <PageHeader title={t('agents.title')} subtitle={t('agents.subtitle')} icon={<Bot className="size-5" />}
        actions={items.length > 0 && <>
          <Chip tone="accent" className="h-7 px-3"><Activity className="size-3" />{fmtNumber(totals.calls, lang)} calls</Chip>
          <Chip tone={totals.calls && totals.errors / totals.calls > 0.02 ? 'warning' : 'success'} className="h-7 px-3"><Gauge className="size-3" />{fmtPct(totals.calls ? totals.errors / totals.calls : 0, lang, 1)} errors</Chip>
          <Chip tone="info" className="h-7 px-3"><Coins className="size-3" />{fmtMoney(totals.cost, lang, 2)}</Chip>
          <Chip tone={degraded ? 'danger' : 'success'} dot pulse={degraded > 0} className="h-7 px-3">{degraded ? `${degraded} degraded` : 'All healthy'}</Chip>
        </>} />
      {q.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} className="h-72 rounded-2xl" />)}</div>
      ) : q.isError ? <div className="panel"><ErrorState error={q.error} onRetry={() => void q.refetch()} /></div>
        : items.length === 0 ? <div className="panel"><EmptyState icon={<Bot className="size-5" />} title={t('common.empty')} /></div> : (
          <motion.div variants={staggerContainer} initial="hidden" animate="show" className="grid gap-4 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
            {items.map((a) => <AgentCard key={a.id} a={a} now={now} />)}
          </motion.div>
        )}
    </div>
  )
}
