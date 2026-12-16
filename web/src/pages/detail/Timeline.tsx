import { useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import {
  AlertOctagon, Bot, Boxes, Brain, CheckCircle2, ChevronDown, CircleDashed, Clock, Coins, FileSearch, Inbox, Loader2, Mail, PackageSearch,
  ScanText, ShieldAlert, ShieldCheck, SkipForward, Truck, UserSearch, Workflow, Wrench, Zap, CalendarClock, FileWarning, Factory, Hourglass,
} from 'lucide-react'
import type { Step } from '../../api/types'
import { Chip, Gauge, EmptyState } from '../../components/ui'
import { cx, fmtMoney, fmtMs, fmtTime, humanize } from '../../utils/format'
import { STEP_TONE, TONE } from '../../utils/meta'
import { fadeUp, staggerContainer } from '../../utils/motion'
import { useLang } from '../../i18n'

function agentIcon(agentId: string) {
  const a = agentId.toLowerCase()
  const c = 'size-4'
  if (a.includes('intake')) return <Inbox className={c} />
  if (a.includes('extract')) return <ScanText className={c} />
  if (a.includes('context') || a.includes('customer')) return <UserSearch className={c} />
  if (a.includes('valid')) return <ShieldCheck className={c} />
  if (a.includes('avail') || a.includes('substit')) return <Boxes className={c} />
  if (a.includes('sourc') || a.includes('realloc')) return <Truck className={c} />
  if (a.includes('orchestr')) return <Workflow className={c} />
  if (a.includes('exec')) return <Zap className={c} />
  if (a.includes('comm')) return <Mail className={c} />
  if (a.includes('status')) return <PackageSearch className={c} />
  if (a.includes('claim') || a.includes('evidence')) return <FileWarning className={c} />
  if (a.includes('safety') || a.includes('shield') || a.includes('guard')) return <ShieldAlert className={c} />
  if (a.includes('schedul') || a.includes('eligib')) return <CalendarClock className={c} />
  if (a.includes('supplier')) return <Factory className={c} />
  if (a.includes('policy')) return <FileSearch className={c} />
  if (a.includes('approval') || a.includes('human')) return <Hourglass className={c} />
  return <Bot className={c} />
}

function StatusIcon({ status }: { status: Step['status'] }) {
  const c = 'size-3.5'
  switch (status) {
    case 'running': return <Loader2 className={cx(c, 'animate-spin')} />
    case 'succeeded': return <CheckCircle2 className={c} />
    case 'failed': return <AlertOctagon className={c} />
    case 'waiting': return <Clock className={c} />
    case 'skipped': return <SkipForward className={c} />
    default: return <CircleDashed className={c} />
  }
}

const TIER_TONE = { rules: 'neutral', small: 'info', multimodal: 'accent', standard: 'accent', reasoning: 'waiting' } as const

function StepItem({ step, maxMs, last }: { step: Step; maxMs: number; last: boolean }) {
  const lang = useLang()
  const [open, setOpen] = useState(step.status === 'failed')
  const tone = TONE[STEP_TONE[step.status]]
  const running = step.status === 'running'
  const failed = step.status === 'failed'
  const dur = step.durationMs
  return (
    <motion.li variants={fadeUp} layout className="relative flex gap-3 pb-3">
      {!last && <span className="absolute top-10 bottom-0 left-[17px] w-px bg-line-strong" aria-hidden />}
      <div className={cx('relative z-[1] grid size-9 shrink-0 place-items-center rounded-xl ring-1', tone.soft, tone.text, running ? 'running-glow ring-sky-500/40' : 'ring-line')}>
        {agentIcon(step.agentId)}
        <span className={cx('absolute -right-1 -bottom-1 grid size-4 place-items-center rounded-full bg-elevated ring-1 ring-line', tone.text)}><StatusIcon status={step.status} /></span>
      </div>
      <div className={cx('min-w-0 flex-1 rounded-xl border p-3 transition-colors',
        failed ? 'border-rose-500/35 bg-rose-500/5' : running ? 'running-shimmer border-sky-500/35 bg-sky-500/5' : 'border-line bg-surface-2/60')}>
        <div className="flex flex-wrap items-start gap-x-3 gap-y-1.5">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-fg">{step.label}</span>
              <Chip tone={STEP_TONE[step.status]}>{humanize(step.status)}</Chip>
              {step.attempts > 1 && <Chip tone={failed ? 'danger' : 'warning'}>{step.attempts} attempts</Chip>}
            </div>
            <div className="mt-0.5 text-xs text-subtle">
              <span className="font-mono">{step.agentId}</span> · {fmtTime(step.startedAt, lang)}{step.endedAt ? ` → ${fmtTime(step.endedAt, lang)}` : ''}
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex flex-col items-end gap-1">
              <span className="flex items-center gap-1">
                <Chip tone={TIER_TONE[step.modelTier] ?? 'neutral'} className="gap-1"><Brain className="size-3" />{step.modelTier}</Chip>
                {step.model && <Chip tone="neutral" className="font-mono">{step.model}</Chip>}
              </span>
              <span className="flex items-center gap-1 text-[11px] text-subtle tabular"><Coins className="size-3" />{fmtMoney(step.costEur, lang, 4)}</span>
            </div>
            <Gauge value={step.confidence} />
          </div>
        </div>

        <div className="mt-2 flex items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-400/15">
            {running ? (
              <motion.div className="h-full w-1/3 rounded-full bg-sky-500/70" animate={{ x: ['-100%', '300%'] }} transition={{ repeat: Infinity, duration: 1.4, ease: 'easeInOut' }} />
            ) : (
              <motion.div className="h-full rounded-full" style={{ background: tone.hex }} initial={{ width: 0 }} animate={{ width: `${Math.max(2, ((dur ?? 0) / maxMs) * 100)}%` }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }} />
            )}
          </div>
          <span className="w-16 text-right text-[11px] text-muted tabular">{running ? 'running…' : fmtMs(step.durationMs)}</span>
        </div>

        {step.outcome && <p className="mt-2 text-xs text-muted">{step.outcome}</p>}
        {step.error && <p className="mt-2 rounded-lg bg-rose-500/10 px-2.5 py-1.5 font-mono text-[11px] text-rose-700 dark:text-rose-300">{step.error}</p>}

        {step.toolCalls.length > 0 && (
          <div className="mt-2">
            <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className="flex items-center gap-1.5 text-xs font-medium text-accent hover:underline">
              <Wrench className="size-3.5" />{step.toolCalls.length} tool call{step.toolCalls.length > 1 ? 's' : ''}
              <ChevronDown className={cx('size-3.5 transition-transform', open && 'rotate-180')} />
            </button>
            <AnimatePresence initial={false}>
              {open && (
                <motion.ul initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="mt-2 space-y-1 overflow-hidden">
                  {step.toolCalls.map((tc, i) => (
                    <li key={i} className="flex flex-wrap items-center gap-2 rounded-lg bg-elevated/60 px-2.5 py-1.5 text-xs ring-1 ring-line">
                      <Chip tone={tc.route === 'a2a' ? 'waiting' : tc.route === 'mcp' ? 'accent' : 'neutral'} className="uppercase">{tc.route}</Chip>
                      <span className="font-mono font-medium text-fg">{tc.capability}</span>
                      <span className="text-subtle">→ {tc.target}</span>
                      <span className="min-w-0 flex-1 truncate text-muted" title={tc.summary}>{tc.summary}</span>
                      <span className="text-subtle tabular">{fmtMs(tc.durationMs)}</span>
                      {tc.ok ? <CheckCircle2 className="size-3.5 text-emerald-500" aria-label="ok" /> : <AlertOctagon className="size-3.5 text-rose-500" aria-label="failed" />}
                    </li>
                  ))}
                </motion.ul>
              )}
            </AnimatePresence>
          </div>
        )}
      </div>
    </motion.li>
  )
}

export function Timeline({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return <EmptyState icon={<Workflow className="size-5" />} title="No steps yet" detail="Agent steps appear here as soon as the workflow starts." />
  const maxMs = Math.max(1, ...steps.map((s) => s.durationMs ?? 0))
  return (
    <motion.ol variants={staggerContainer} initial="hidden" animate="show" className="pt-2">
      {steps.map((s, i) => <StepItem key={s.stepId} step={s} maxMs={maxMs} last={i === steps.length - 1} />)}
    </motion.ol>
  )
}
