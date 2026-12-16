import { motion } from 'motion/react'
import { CalendarDays, CheckCircle2, Clock, Coins, GitCompareArrows, Lightbulb, Route, Sparkles } from 'lucide-react'
import type { Proposal, ProposalOption } from '../../api/types'
import { AutonomyChip, Chip, EmptyState, Gauge } from '../../components/ui'
import { cx, fmtDate, fmtDateTime, fmtMoney, humanize } from '../../utils/format'
import { fadeUp, staggerContainer } from '../../utils/motion'
import { useLang } from '../../i18n'

function OptionCard({ o }: { o: ProposalOption }) {
  const lang = useLang()
  return (
    <motion.article variants={fadeUp} layout
      className={cx('relative flex flex-col rounded-2xl border p-4 transition-shadow',
        o.selected ? 'border-indigo-500/50 bg-indigo-500/8 shadow-lg shadow-indigo-500/15' : 'border-line bg-surface-2/60')}>
      {o.selected && (
        <span className="absolute -top-2.5 left-4 inline-flex items-center gap-1 rounded-full bg-accent-gradient px-2 py-0.5 text-[10px] font-semibold text-white shadow">
          <CheckCircle2 className="size-3" /> Selected
        </span>
      )}
      <div className="flex items-start justify-between gap-2">
        <h4 className="text-sm font-semibold">{o.label}</h4>
        <Chip tone={o.selected ? 'accent' : 'neutral'}>{humanize(o.kind)}</Chip>
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2 text-xs">
        <div><dt className="flex items-center gap-1 text-subtle"><Coins className="size-3" />Cost</dt><dd className="font-semibold tabular">{fmtMoney(o.costEur, lang)}</dd></div>
        <div><dt className="flex items-center gap-1 text-subtle"><Clock className="size-3" />Lead</dt><dd className="font-semibold tabular">{o.leadTimeDays} d</dd></div>
        <div><dt className="flex items-center gap-1 text-subtle"><CalendarDays className="size-3" />Delivery</dt><dd className="font-semibold">{fmtDate(o.deliveryDate, lang)}</dd></div>
      </dl>
      <p className="mt-3 text-xs text-muted">{o.impact}</p>
      {o.details.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs text-muted">
          {o.details.map((d, i) => <li key={i} className="flex gap-1.5"><span className="mt-1.5 size-1 shrink-0 rounded-full bg-indigo-400" />{d}</li>)}
        </ul>
      )}
      <div className="mt-auto pt-3">
        <div className="flex items-center justify-between text-[11px] text-subtle"><span>Score</span><span className="tabular">{Math.round(o.score * 100)}</span></div>
        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-400/20">
          <motion.div className="h-full rounded-full bg-accent-gradient" initial={{ width: 0 }} animate={{ width: `${Math.min(100, o.score * 100)}%` }} transition={{ duration: 0.8 }} />
        </div>
      </div>
    </motion.article>
  )
}

function VersionDiff({ prev, next }: { prev: Proposal; next: Proposal }) {
  const lang = useLang()
  const rows: { label: string; from: string; to: string }[] = []
  if (prev.selected.optionId !== next.selected.optionId) rows.push({ label: 'Selected option', from: prev.selected.label, to: next.selected.label })
  if (prev.selected.costEur !== next.selected.costEur) rows.push({ label: 'Cost', from: fmtMoney(prev.selected.costEur, lang), to: fmtMoney(next.selected.costEur, lang) })
  if (prev.selected.deliveryDate !== next.selected.deliveryDate) rows.push({ label: 'Delivery', from: fmtDate(prev.selected.deliveryDate, lang), to: fmtDate(next.selected.deliveryDate, lang) })
  if (prev.autonomyLevel !== next.autonomyLevel) rows.push({ label: 'Autonomy', from: prev.autonomyLevel, to: next.autonomyLevel })
  if (prev.totalValue !== next.totalValue) rows.push({ label: 'Total value', from: fmtMoney(prev.totalValue, lang), to: fmtMoney(next.totalValue, lang) })
  if (rows.length === 0) return <p className="text-xs text-subtle">No change in the selected option.</p>
  return (
    <div className="overflow-hidden rounded-lg font-mono text-[11px] ring-1 ring-line">
      {rows.map((r) => (
        <div key={r.label}>
          <div className="bg-rose-500/10 px-2.5 py-1 text-rose-700 dark:text-rose-300">− {r.label}: {r.from}</div>
          <div className="bg-emerald-500/10 px-2.5 py-1 text-emerald-700 dark:text-emerald-300">+ {r.label}: {r.to}</div>
        </div>
      ))}
    </div>
  )
}

export function ProposalView({ proposal, history }: { proposal: Proposal | null; history: Proposal[] }) {
  const lang = useLang()
  if (!proposal) return <EmptyState icon={<Lightbulb className="size-5" />} title="No proposal yet" detail="The orchestrator consolidates a proposal once checks complete." />
  const options = [proposal.selected, ...proposal.alternatives.filter((a) => a.optionId !== proposal.selected.optionId)]
  const versions = [...history].sort((a, b) => a.version - b.version)
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start gap-4 rounded-2xl border border-line bg-surface-2/60 p-4">
        <Gauge value={proposal.confidence} size={64} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Sparkles className="size-4 text-accent" />
            <span className="text-sm font-semibold">Proposal v{proposal.version}</span>
            <AutonomyChip level={proposal.autonomyLevel} />
            {proposal.totalValue !== null && <Chip tone="neutral" className="tabular">{fmtMoney(proposal.totalValue, lang)}</Chip>}
            <span className="text-[11px] text-subtle">{fmtDateTime(proposal.createdAt, lang)}</span>
          </div>
          <p className="mt-1.5 text-sm text-fg">{proposal.summary}</p>
          <p className="mt-1 text-xs text-muted">{proposal.justification}</p>
          {proposal.editInstruction && <p className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-indigo-500/10 px-2 py-1 text-xs text-accent">✎ “{proposal.editInstruction}”</p>}
        </div>
      </div>

      <motion.div variants={staggerContainer} initial="hidden" animate="show" className="grid gap-4 pt-2 md:grid-cols-2 xl:grid-cols-3">
        {options.map((o) => <OptionCard key={o.optionId} o={{ ...o, selected: o.optionId === proposal.selected.optionId }} />)}
      </motion.div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-line p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-muted uppercase"><Route className="size-3.5" />Routing reasons</h4>
          <ul className="space-y-1 text-xs">{proposal.routingReasons.length ? proposal.routingReasons.map((r, i) => <li key={i}>• {r}</li>) : <li className="text-subtle">—</li>}</ul>
        </div>
        <div className="rounded-xl border border-line p-3">
          <h4 className="mb-2 text-xs font-semibold text-muted uppercase">Cited findings</h4>
          <div className="flex flex-wrap gap-1">{proposal.citedFindings.length ? proposal.citedFindings.map((f) => <Chip key={f} tone="warning" className="font-mono">{f}</Chip>) : <span className="text-xs text-subtle">—</span>}</div>
        </div>
        <div className="rounded-xl border border-line p-3">
          <h4 className="mb-2 text-xs font-semibold text-muted uppercase">Data used</h4>
          <div className="flex flex-wrap gap-1">{proposal.dataUsed.length ? proposal.dataUsed.map((d) => <Chip key={d} tone="info" className="font-mono">{d}</Chip>) : <span className="text-xs text-subtle">—</span>}</div>
        </div>
      </div>

      {versions.length > 1 && (
        <div>
          <h4 className="mb-2 flex items-center gap-1.5 text-sm font-semibold"><GitCompareArrows className="size-4 text-accent" />Version history</h4>
          <ol className="space-y-3">
            {versions.map((v, i) => (
              <li key={v.proposalId + v.version} className="rounded-xl border border-line p-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Chip tone={v.version === proposal.version ? 'accent' : 'neutral'}>v{v.version}</Chip>
                  <span className="text-subtle">{fmtDateTime(v.createdAt, lang)}</span>
                  <span className="font-medium">{v.selected.label}</span>
                </div>
                {v.editInstruction && <p className="mt-1.5 text-xs text-accent">Instruction: “{v.editInstruction}”</p>}
                {i > 0 && <div className="mt-2"><VersionDiff prev={versions[i - 1]} next={v} /></div>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )
}
