import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { AlertOctagon, BadgeCheck, ClipboardCheck, ShieldQuestion, Siren, UserCheck } from 'lucide-react'
import type { Command, RequestSummary, State } from '../api/types'
import { endpoints } from '../api/endpoints'
import { useLive } from '../store/live'
import { useUi } from '../store/ui'
import { useT, useLang } from '../i18n'
import { AutonomyChip, Button, Chip, EmptyState, PageHeader, Ring } from '../components/ui'
import { CommandDialog } from '../components/CommandDialog'
import { COMMAND_ICON, COMMAND_VARIANT } from '../components/commandMeta'
import { availableCommands } from '../utils/permissions'
import { cx, fmtDuration, fmtMoney, fmtRelative, humanize } from '../utils/format'
import { useNow } from '../utils/hooks'
import { SEVERITY_RANK, SEVERITY_TONE } from '../utils/meta'

function TopFindings({ id }: { id: string }) {
  const q = useQuery({ queryKey: ['approval-detail', id], queryFn: () => endpoints.request(id), staleTime: 15000 })
  if (q.isLoading) return <div className="skeleton mt-2 h-8" />
  const f = [...(q.data?.findings ?? [])].sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]).slice(0, 3)
  if (f.length === 0) return null
  return (
    <ul className="mt-2 space-y-1">
      {f.map((x) => (
        <li key={x.findingId} className="flex items-start gap-1.5 text-[11px]">
          <Chip tone={SEVERITY_TONE[x.severity]} className="shrink-0">{humanize(x.type)}</Chip>
          <span className="line-clamp-1 text-muted" title={x.message}>{x.message}</span>
        </li>
      ))}
    </ul>
  )
}

function SlaRing({ r, now }: { r: RequestSummary; now: number }) {
  if (!r.slaDueAt) return <Ring value={0} size={42}>—</Ring>
  const start = new Date(r.receivedAt).getTime()
  const due = new Date(r.slaDueAt).getTime()
  const remaining = due - now
  const frac = due > start ? Math.max(0, remaining) / (due - start) : 0
  const tone = r.slaStatus === 'breached' || remaining < 0 ? 'danger' : r.slaStatus === 'at-risk' ? 'warning' : 'success'
  return (
    <div title={`SLA ${r.slaStatus}`}>
      <Ring value={frac} size={44} tone={tone}>
        <span className={cx(tone === 'danger' && 'text-rose-500')}>{remaining < 0 ? '−' : ''}{fmtDuration(Math.abs(remaining) / 1000).split(' ')[0]}</span>
      </Ring>
    </div>
  )
}

function Card({ r, now, onCommand }: { r: RequestSummary; now: number; onCommand: (c: Command) => void }) {
  const lang = useLang()
  const t = useT()
  const role = useUi((s) => s.role)
  const cmds = availableCommands(role, r.state).filter((c) => c !== 'comment' && c !== 'cancel').slice(0, 3)
  return (
    <motion.article layout initial={{ opacity: 0, y: 12, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, scale: 0.95 }}
      transition={{ type: 'spring', stiffness: 380, damping: 32 }}
      className="panel-solid group p-4 transition-shadow hover:shadow-xl">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <Link to={`/requests/${r.requestId}`} className="font-mono text-xs font-semibold text-accent hover:underline">{r.requestId}</Link>
            {r.scenarioId && <Chip tone="accent">{r.scenarioId}</Chip>}
          </div>
          <p className="mt-1 line-clamp-2 text-sm font-medium">{r.subject}</p>
          <p className="mt-0.5 flex items-center gap-1 text-xs text-muted">
            {r.requester.displayName || r.requester.name}
            {r.requester.verified ? <BadgeCheck className="size-3.5 text-emerald-500" /> : <ShieldQuestion className="size-3.5 text-amber-500" />}
          </p>
        </div>
        <SlaRing r={r} now={now} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <AutonomyChip level={r.autonomyLevel} />
        <Chip tone="neutral">{t(`enum.${r.requestType}`)}</Chip>
        {r.findingCount > 0 && <Chip tone="warning">{r.findingCount} findings</Chip>}
        <span className="ml-auto text-sm font-semibold tabular">{fmtMoney(r.value, lang)}</span>
      </div>
      {r.findingCount > 0 && <TopFindings id={r.requestId} />}
      <div className="mt-3 flex items-center gap-1.5 border-t border-line pt-3">
        <span className="mr-auto truncate text-[11px] text-subtle">{r.currentStep ?? fmtRelative(r.updatedAt, now, lang)}</span>
        {cmds.map((c) => (
          <Button key={c} size="sm" variant={c === 'approve' || c === 'reject' || c === 'retry' ? COMMAND_VARIANT[c] : 'secondary'} icon={COMMAND_ICON[c]} onClick={() => onCommand(c)} aria-label={`${t(`action.${c}`)} ${r.requestId}`}>
            {c === 'edit' ? 'Edit' : t(`action.${c}`)}
          </Button>
        ))}
      </div>
    </motion.article>
  )
}

export default function Approvals() {
  const t = useT()
  const requests = useLive((s) => s.requests)
  const now = useNow(1000)
  const [pending, setPending] = useState<{ id: string; c: Command } | null>(null)

  const cols = useMemo(() => {
    const by = (s: State) => Object.values(requests).filter((r) => r.state === s).sort((a, b) => (a.slaDueAt ?? '').localeCompare(b.slaDueAt ?? ''))
    return [
      { id: 'AwaitingApproval' as const, title: t('approvals.awaiting'), icon: <UserCheck className="size-4" />, tone: 'text-violet-500', bar: 'bg-violet-500', items: by('AwaitingApproval') },
      { id: 'Escalated' as const, title: t('approvals.escalated'), icon: <Siren className="size-4" />, tone: 'text-amber-500', bar: 'bg-amber-500', items: by('Escalated') },
      { id: 'Failed' as const, title: t('approvals.failed'), icon: <AlertOctagon className="size-4" />, tone: 'text-rose-500', bar: 'bg-rose-500', items: by('Failed') },
    ]
  }, [requests, t])

  return (
    <div>
      <PageHeader title={t('approvals.title')} subtitle={t('approvals.subtitle')} icon={<ClipboardCheck className="size-5" />} />
      <div className="grid gap-4 lg:grid-cols-3">
        {cols.map((col) => (
          <section key={col.id} className="panel flex min-h-[420px] flex-col" aria-label={col.title}>
            <header className="flex items-center gap-2 px-4 pt-4 pb-3">
              <span className={col.tone}>{col.icon}</span>
              <h2 className="text-sm font-semibold">{col.title}</h2>
              <motion.span key={col.items.length} initial={{ scale: 1.4 }} animate={{ scale: 1 }} className="ml-auto rounded-full bg-surface-2 px-2 py-0.5 text-xs font-semibold tabular ring-1 ring-line">{col.items.length}</motion.span>
            </header>
            <div className={cx('mx-4 mb-3 h-0.5 rounded-full', col.bar)} />
            <div className="flex-1 space-y-3 overflow-y-auto px-3 pb-3">
              <AnimatePresence initial={false}>
                {col.items.map((r) => <Card key={r.requestId} r={r} now={now} onCommand={(c) => setPending({ id: r.requestId, c })} />)}
              </AnimatePresence>
              {col.items.length === 0 && <EmptyState title={t('approvals.empty')} />}
            </div>
          </section>
        ))}
      </div>
      <CommandDialog requestId={pending?.id ?? ''} command={pending?.c ?? null} onClose={() => setPending(null)} />
    </div>
  )
}
