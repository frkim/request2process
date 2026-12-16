import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import {
  ArrowLeft, BadgeCheck, Clock, Coins, Copy, FileStack, GitBranch, Handshake, Lightbulb, ListTree, Mail, MessageSquareText,
  ScrollText, ShieldAlert, ShieldQuestion, Table2, Workflow,
} from 'lucide-react'
import type { Command, RequestDetail as Detail } from '../api/types'
import { endpoints } from '../api/endpoints'
import { ApiError } from '../api/client'
import { queryClient } from '../api/queryClient'
import { useLive } from '../store/live'
import { useUi } from '../store/ui'
import { useT, useLang } from '../i18n'
import { AutonomyChip, Button, Chip, EmptyState, ErrorState, KeyValue, Panel, ProgressBar, SkeletonRows, SlaBadge, StateChip, Tabs, Skeleton } from '../components/ui'
import { CommandDialog } from '../components/CommandDialog'
import { COMMAND_ICON, COMMAND_VARIANT } from '../components/commandMeta'
import { availableCommands } from '../utils/permissions'
import { cx, fmtDateTime, fmtDuration, fmtMoney, humanize, shortHash } from '../utils/format'
import { useNow } from '../utils/hooks'
import { isInFlight } from '../utils/meta'
import { Timeline } from './detail/Timeline'
import { LinesTable } from './detail/Lines'
import { FindingsList } from './detail/Findings'
import { ProposalView } from './detail/Proposal'
import { Messages } from './detail/Messages'
import { AuditTab, Partners } from './detail/Exchanges'
import { TeamsCard } from './detail/TeamsCard'

type Tab = 'timeline' | 'lines' | 'findings' | 'proposal' | 'messages' | 'partners' | 'audit' | 'teams'

function useLiveDetail(id: string) {
  const query = useQuery({ queryKey: ['request', id], queryFn: ({ signal }) => endpoints.request(id, signal), enabled: !!id })
  const tick = useLive((s) => s.stepTick[id] ?? 0)
  const updatedAt = useLive((s) => s.requests[id]?.updatedAt)
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    void queryClient.invalidateQueries({ queryKey: ['request', id] })
  }, [tick, updatedAt, id])
  return query
}

function Aside({ d }: { d: Detail }) {
  const lang = useLang()
  return (
    <div className="space-y-4">
      <Panel title="Requester" icon={d.requester.verified ? <BadgeCheck className="size-4" /> : <ShieldQuestion className="size-4" />}>
        <div className="flex items-center gap-3">
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-gradient font-semibold text-white">{(d.requester.displayName || d.requester.name || '?').slice(0, 1)}</span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">{d.requester.name || d.requester.displayName}</p>
            <p className="truncate text-xs text-subtle">{d.requester.address}</p>
          </div>
        </div>
        <div className="mt-3">
          {d.requester.verified
            ? <Chip tone="success"><BadgeCheck className="size-3" />Verified · {d.requester.partyId}</Chip>
            : <Chip tone="danger"><ShieldAlert className="size-3" />Unverified sender — not in master data</Chip>}
        </div>
        <div className="mt-3">
          <KeyValue items={[
            { k: 'Type', v: humanize(d.requester.type) }, { k: 'Entity', v: d.entity },
            { k: 'Language', v: d.language.toUpperCase() }, { k: 'Channel', v: humanize(d.channel) },
          ]} />
        </div>
      </Panel>
      <Panel title="Processing" icon={<Clock className="size-4" />}>
        <KeyValue items={[
          { k: 'Workstream', v: d.workstream }, { k: 'Pattern', v: d.processPattern },
          { k: 'Priority', v: humanize(d.priority) }, { k: 'Owner', v: d.owner ?? '—' },
          { k: 'Processing', v: fmtDuration(d.processingSeconds) }, { k: 'Human wait', v: fmtDuration(d.humanWaitSeconds) },
          { k: 'Cost', v: <span className="tabular">{fmtMoney(d.costEur, lang, 4)}</span> }, { k: 'Touchless', v: d.touchless === null ? '—' : d.touchless ? 'Yes' : 'No' },
        ]} />
        <p className="mt-3 truncate font-mono text-[10px] text-subtle" title={d.correlationId}>corr {d.correlationId}</p>
      </Panel>
      {d.outcome && (
        <Panel title="Outcome" icon={<FileStack className="size-4" />}>
          <ul className="space-y-1.5">
            {d.outcome.sorReferences.map((r) => (
              <li key={`${r.system}-${r.id}`} className="flex items-center gap-2 text-xs">
                <Chip tone="success" className="uppercase">{r.system}</Chip>
                <span className="text-muted">{humanize(r.type)}</span>
                <Link to={`/systems?system=${r.system}`} className="ml-auto font-mono font-medium text-accent hover:underline">{r.id}</Link>
              </li>
            ))}
            {d.outcome.sorReferences.length === 0 && <li className="text-xs text-subtle">No write in systems of record.</li>}
          </ul>
        </Panel>
      )}
      {d.approval && (
        <Panel title="Approval" icon={<MessageSquareText className="size-4" />}>
          <KeyValue cols={1} items={[
            { k: 'Approver group', v: d.approval.approverGroup },
            { k: 'Level', v: <AutonomyChip level={d.approval.level} /> },
            { k: 'Requested', v: fmtDateTime(d.approval.requestedAt, lang) },
            { k: 'Due', v: fmtDateTime(d.approval.dueAt, lang) },
            { k: 'Reassigned to', v: d.approval.reassignedTo ?? '—' },
          ]} />
        </Panel>
      )}
      <Panel title="Versions in force" icon={<GitBranch className="size-4" />}>
        <KeyValue cols={1} items={[
          { k: 'Profile', v: <span className="font-mono text-xs">{d.profileId} · {d.versions.profileVersion}</span> },
          { k: 'Pack', v: <span className="font-mono text-xs">{d.versions.packVersion}</span> },
          { k: 'Policy', v: <span className="font-mono text-xs" title={d.versions.policyHash}>{d.versions.policyVersion} · {shortHash(d.versions.policyHash)}</span> },
        ]} />
      </Panel>
    </div>
  )
}

export default function RequestDetailPage() {
  const { id = '' } = useParams()
  const t = useT()
  const lang = useLang()
  const role = useUi((s) => s.role)
  const [params, setParams] = useSearchParams()
  const tab = (params.get('tab') as Tab) || 'timeline'
  const setTab = (v: Tab) => { const n = new URLSearchParams(params); n.set('tab', v); setParams(n, { replace: true }) }
  const [command, setCommand] = useState<Command | null>(null)
  const query = useLiveDetail(id)
  const summary = useLive((s) => s.requests[id])
  const now = useNow(1000)

  const d = useMemo(() => {
    if (!query.data) return null
    if (summary && summary.updatedAt > query.data.updatedAt) return { ...query.data, ...summary }
    return query.data
  }, [query.data, summary])

  if (query.isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-32 rounded-2xl" />
        <div className="panel p-4"><SkeletonRows rows={8} /></div>
      </div>
    )
  }
  if (query.isError || !d) {
    const notFound = query.error instanceof ApiError && query.error.status === 404
    return (
      <div className="panel">
        {notFound ? <EmptyState icon={<ListTree className="size-5" />} title={t('detail.notFound')} detail={id} action={<Link to="/requests"><Button size="sm">{t('detail.back')}</Button></Link>} />
          : <ErrorState error={query.error} onRetry={() => void query.refetch()} />}
      </div>
    )
  }

  const commands = availableCommands(role, d.state)
  const closed = d.state === 'Closed' || d.state === 'Rejected'
  const tabs: { id: Tab; label: string; count?: number | null; icon: ReactNode }[] = [
    { id: 'timeline', label: t('detail.timeline'), count: d.steps.length, icon: <Workflow className="size-3.5" /> },
    { id: 'lines', label: t('detail.lines'), count: d.lines.length, icon: <Table2 className="size-3.5" /> },
    { id: 'findings', label: t('detail.findings'), count: d.findings.length, icon: <ShieldAlert className="size-3.5" /> },
    { id: 'proposal', label: t('detail.proposal'), count: d.proposal ? d.proposal.version : null, icon: <Lightbulb className="size-3.5" /> },
    { id: 'messages', label: t('detail.messages'), count: d.thread.length + 1, icon: <Mail className="size-3.5" /> },
    { id: 'partners', label: t('detail.partners'), count: d.partnerExchanges.length, icon: <Handshake className="size-3.5" /> },
    { id: 'audit', label: t('detail.audit'), count: d.decisions.length, icon: <ScrollText className="size-3.5" /> },
    { id: 'teams', label: t('detail.teams'), count: d.approval ? 1 : 0, icon: <MessageSquareText className="size-3.5" /> },
  ]

  return (
    <div>
      <Link to="/requests" className="mb-3 inline-flex items-center gap-1.5 text-xs text-subtle hover:text-fg"><ArrowLeft className="size-3.5" />{t('detail.back')}</Link>

      <motion.section layout className="panel relative mb-4 overflow-hidden p-5">
        <div className="pointer-events-none absolute -top-24 -right-24 size-64 rounded-full bg-indigo-500/15 blur-3xl" />
        <div className="relative flex flex-wrap items-start gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-sm font-semibold text-accent">{d.requestId}</span>
              <button type="button" aria-label="Copy request id" onClick={() => void navigator.clipboard?.writeText(d.requestId)} className="rounded p-0.5 text-subtle hover:text-fg"><Copy className="size-3.5" /></button>
              {d.scenarioId && <Chip tone="accent">{d.scenarioId}</Chip>}
              <Chip tone="neutral">{t(`enum.${d.requestType}`)}</Chip>
              {d.sorReference && <Chip tone="success">{d.sorReference}</Chip>}
            </div>
            <h1 className="mt-1.5 text-xl font-semibold tracking-tight">{d.subject}</h1>
            <p className="mt-1 flex flex-wrap items-center gap-1.5 text-sm text-muted">
              {d.requester.displayName || d.requester.name}
              {d.requester.verified ? <BadgeCheck className="size-4 text-emerald-500" aria-label="Verified requester" /> : <span className="inline-flex items-center gap-1 text-amber-600 dark:text-amber-300"><ShieldQuestion className="size-4" />unverified</span>}
              <span className="text-subtle">· received {fmtDateTime(d.receivedAt, lang)}</span>
            </p>
          </div>
          <div className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
            <div><p className="text-[11px] text-subtle uppercase">{t('col.state')}</p><StateChip state={d.state} className="mt-1 text-xs" /></div>
            <div><p className="text-[11px] text-subtle uppercase">{t('col.autonomy')}</p><div className="mt-1"><AutonomyChip level={d.autonomyLevel} /></div></div>
            <div><p className="text-[11px] text-subtle uppercase">{t('col.value')}</p><p className="mt-0.5 text-lg font-semibold tabular">{fmtMoney(d.value, lang)}</p></div>
            <div><p className="text-[11px] text-subtle uppercase">{t('col.sla')}</p><div className="mt-1"><SlaBadge status={d.slaStatus} dueAt={d.slaDueAt} now={now} closed={closed} /></div></div>
          </div>
        </div>
        {isInFlight(d.state) && (
          <div className="relative mt-4 flex items-center gap-3">
            <ProgressBar value={d.progress} className="flex-1" />
            <span className="text-xs text-muted">{d.currentStep ?? '…'} · {Math.round(d.progress * 100)}%</span>
          </div>
        )}
        <div className="relative mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4">
          {commands.length === 0 && <span className="text-xs text-subtle">Role <span className="font-medium capitalize text-fg">{role}</span> has no action available in state {humanize(d.state)}.</span>}
          {commands.map((c) => (
            <Button key={c} size="sm" variant={c === 'approve' || c === 'edit' || c === 'reject' || c === 'retry' ? COMMAND_VARIANT[c] : 'secondary'} icon={COMMAND_ICON[c]} onClick={() => setCommand(c)}>
              {t(`action.${c}`)}
            </Button>
          ))}
          <span className="ml-auto flex items-center gap-1.5 text-[11px] text-subtle"><Coins className="size-3.5" />{fmtMoney(d.costEur, lang, 4)} · profile <span className="font-mono">{d.profileId}</span></span>
        </div>
      </motion.section>

      <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
        <div className="panel min-w-0">
          <div className="px-3"><Tabs label="Request sections" tabs={tabs} value={tab} onChange={setTab} /></div>
          <motion.div key={tab} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.2 }} className={cx('p-4')}>
            {tab === 'timeline' && <Timeline steps={d.steps} />}
            {tab === 'lines' && <LinesTable lines={d.lines} steps={d.steps} />}
            {tab === 'findings' && <FindingsList findings={d.findings} />}
            {tab === 'proposal' && <ProposalView proposal={d.proposal} history={d.proposalHistory} />}
            {tab === 'messages' && <Messages detail={d} />}
            {tab === 'partners' && <Partners exchanges={d.partnerExchanges} />}
            {tab === 'audit' && <AuditTab detail={d} />}
            {tab === 'teams' && <TeamsCard approval={d.approval} />}
          </motion.div>
        </div>
        <Aside d={d} />
      </div>

      <CommandDialog requestId={d.requestId} command={command} onClose={() => setCommand(null)} onDone={(nd) => queryClient.setQueryData(['request', id], nd)} />
    </div>
  )
}
