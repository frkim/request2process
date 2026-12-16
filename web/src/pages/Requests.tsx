import { useEffect, useMemo, useRef } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AnimatePresence, motion, useAnimate } from 'motion/react'
import { ArrowDown, ArrowUp, BadgeCheck, FilterX, ListChecks, Search, ShieldQuestion } from 'lucide-react'
import type { RequestSummary } from '../api/types'
import { useLive } from '../store/live'
import { useT, useLang } from '../i18n'
import { AutonomyChip, Button, Chip, EmptyState, PageHeader, ProgressBar, SkeletonRows, SlaBadge, StateChip } from '../components/ui'
import { cx, fmtDuration, fmtMoney, fmtRelative, humanize } from '../utils/format'
import { useNow } from '../utils/hooks'
import { isInFlight, STATES } from '../utils/meta'

const FILTERS = [
  { key: 'state', label: 'col.state', options: STATES as string[] },
  { key: 'requestType', label: 'col.type', options: ['sales-order', 'order-change', 'order-status-query', 'claim', 'supplier-confirmation', 'service-request', 'off-topic'] },
  { key: 'channel', label: 'col.channel', options: ['email', 'teams', 'portal', 'api', 'a2a'] },
  { key: 'requesterType', label: 'col.requesterType', options: ['business-customer', 'supplier', 'employee', 'partner-agent', 'unknown'] },
  { key: 'processPattern', label: 'col.pattern', options: ['fulfil', 'inform', 'investigate', 'schedule', 'approve'] },
  { key: 'autonomyLevel', label: 'col.autonomy', options: ['autonomous', 'simple-approval', 'expert-approval', 'escalation'] },
  { key: 'workstream', label: 'col.workstream', options: ['order-to-cash', 'service', 'procure-to-pay'] },
  { key: 'slaStatus', label: 'col.sla', options: ['ok', 'at-risk', 'breached'] },
] as const

type SortKey = 'requestId' | 'requester' | 'requestType' | 'state' | 'value' | 'slaDueAt' | 'age' | 'progress' | 'updatedAt'

function sortValue(r: RequestSummary, k: SortKey): string | number {
  switch (k) {
    case 'requester': return (r.requester.displayName || r.requester.name).toLowerCase()
    case 'value': return r.value ?? -1
    case 'slaDueAt': return r.slaDueAt ?? '9999'
    case 'age': return -new Date(r.receivedAt).getTime()
    case 'progress': return r.progress
    case 'requestId': return r.requestId
    case 'requestType': return r.requestType
    case 'state': return STATES.indexOf(r.state)
    default: return r.updatedAt
  }
}

function Row({ r, now, onOpen }: { r: RequestSummary; now: number; onOpen: () => void }) {
  const t = useT()
  const lang = useLang()
  const [scope, animate] = useAnimate<HTMLTableRowElement>()
  const prev = useRef(r.updatedAt)
  useEffect(() => {
    if (prev.current !== r.updatedAt && scope.current) {
      prev.current = r.updatedAt
      void animate(scope.current, { backgroundColor: ['rgba(99,102,241,0.22)', 'rgba(99,102,241,0)'] }, { duration: 1.4, ease: 'easeOut' })
    }
  }, [r.updatedAt, animate, scope])
  const closed = r.state === 'Closed' || r.state === 'Rejected'
  const ageSec = ((r.closedAt ? new Date(r.closedAt).getTime() : now) - new Date(r.receivedAt).getTime()) / 1000
  const inflight = isInFlight(r.state)
  return (
    <motion.tr
      ref={scope}
      layout="position"
      initial={{ opacity: 0, y: -6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 36 }}
      onClick={onOpen}
      onKeyDown={(e) => { if (e.key === 'Enter') onOpen() }}
      tabIndex={0}
      className="cursor-pointer"
    >
      <td>
        <div className="font-mono text-xs font-medium text-accent">{r.requestId}</div>
        <div className="max-w-[260px] truncate text-xs text-muted" title={r.subject}>{r.subject}</div>
      </td>
      <td>
        <div className="flex items-center gap-1.5">
          <span className="max-w-[180px] truncate font-medium">{r.requester.displayName || r.requester.name}</span>
          {r.requester.verified ? <BadgeCheck className="size-3.5 shrink-0 text-emerald-500" aria-label="Verified" /> : <ShieldQuestion className="size-3.5 shrink-0 text-amber-500" aria-label="Unverified" />}
        </div>
        <div className="text-[11px] text-subtle">{humanize(r.requester.type)} · {r.entity}</div>
      </td>
      <td>
        <div className="text-xs">{t(`enum.${r.requestType}`)}</div>
        <div className="text-[11px] text-subtle">{humanize(r.channel)} · {r.processPattern}</div>
      </td>
      <td>
        <StateChip state={r.state} />
        {r.scenarioId && <Chip tone="accent" className="ml-1">{r.scenarioId}</Chip>}
      </td>
      <td className="min-w-[140px]">
        {inflight ? (
          <div>
            <ProgressBar value={r.progress} />
            <div className="mt-1 truncate text-[11px] text-subtle">{r.currentStep ?? '…'}</div>
          </div>
        ) : <span className="truncate text-[11px] text-subtle">{r.currentStep ?? r.sorReference ?? '—'}</span>}
      </td>
      <td><AutonomyChip level={r.autonomyLevel} /></td>
      <td className="text-right font-medium tabular">{fmtMoney(r.value, lang)}</td>
      <td><SlaBadge status={r.slaStatus} dueAt={r.slaDueAt} now={now} closed={closed} /></td>
      <td className="text-xs text-muted tabular">{fmtDuration(ageSec)}</td>
      <td className="text-[11px] text-subtle tabular">{fmtRelative(r.updatedAt, now, lang)}</td>
    </motion.tr>
  )
}

export default function Requests() {
  const t = useT()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const requests = useLive((s) => s.requests)
  const loaded = useLive((s) => s.snapshotLoaded)
  const now = useNow(5000)

  const sort = (params.get('sort') as SortKey) || 'updatedAt'
  const dir = params.get('dir') === 'asc' ? 'asc' : 'desc'
  const q = params.get('q') ?? ''

  const entities = useMemo(() => Array.from(new Set(Object.values(requests).map((r) => r.entity))).sort(), [requests])

  const rows = useMemo(() => {
    const s = q.trim().toLowerCase()
    const list = Object.values(requests).filter((r) => {
      for (const f of FILTERS) {
        const v = params.get(f.key)
        if (v && (r as unknown as Record<string, unknown>)[f.key] !== v) return false
      }
      const ent = params.get('entity')
      if (ent && r.entity !== ent) return false
      if (s && !(`${r.requestId} ${r.subject} ${r.requester.name} ${r.requester.displayName} ${r.requester.address} ${r.requester.partyId ?? ''} ${r.sorReference ?? ''} ${r.scenarioId ?? ''}`.toLowerCase().includes(s))) return false
      return true
    })
    list.sort((a, b) => {
      const va = sortValue(a, sort)
      const vb = sortValue(b, sort)
      const c = va < vb ? -1 : va > vb ? 1 : 0
      return dir === 'asc' ? c : -c
    })
    return list
  }, [requests, params, q, sort, dir])

  const set = (k: string, v: string) => {
    const next = new URLSearchParams(params)
    if (v) next.set(k, v)
    else next.delete(k)
    setParams(next, { replace: true })
  }
  const toggleSort = (k: SortKey) => {
    const next = new URLSearchParams(params)
    if (sort === k) next.set('dir', dir === 'asc' ? 'desc' : 'asc')
    else { next.set('sort', k); next.set('dir', 'desc') }
    setParams(next, { replace: true })
  }
  const activeFilters = [...params.keys()].filter((k) => k !== 'sort' && k !== 'dir').length

  const th = (k: SortKey | undefined, label: string, className?: string) => (
    <th key={label} className={className} aria-sort={k && sort === k ? (dir === 'asc' ? 'ascending' : 'descending') : undefined}>
      {k ? (
        <button type="button" onClick={() => toggleSort(k)} className="inline-flex items-center gap-1 uppercase hover:text-fg">
          {label}
          {sort === k && (dir === 'asc' ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" />)}
        </button>
      ) : label}
    </th>
  )

  return (
    <div>
      <PageHeader title={t('requests.title')} subtitle={t('requests.subtitle')} icon={<ListChecks className="size-5" />}
        actions={<Chip tone="accent" className="h-7 px-3 text-xs">{t('requests.count', { n: rows.length })}</Chip>} />

      <div className="panel mb-3 flex flex-wrap items-end gap-2 p-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle" />
          <input type="search" className="input pl-9" placeholder={t('top.search')} value={q} onChange={(e) => set('q', e.target.value)} aria-label={t('common.search')} />
        </div>
        {FILTERS.map((f) => (
          <select key={f.key} className="input w-auto max-w-[170px] text-xs" value={params.get(f.key) ?? ''} onChange={(e) => set(f.key, e.target.value)} aria-label={t(f.label)}>
            <option value="">{t(f.label)}: {t('common.all')}</option>
            {f.options.map((o) => <option key={o} value={o}>{f.key === 'requestType' || f.key === 'autonomyLevel' ? t(`enum.${o}`) : humanize(o)}</option>)}
          </select>
        ))}
        <select className="input w-auto text-xs" value={params.get('entity') ?? ''} onChange={(e) => set('entity', e.target.value)} aria-label={t('col.entity')}>
          <option value="">{t('col.entity')}: {t('common.all')}</option>
          {entities.map((e) => <option key={e} value={e}>{e}</option>)}
        </select>
        {activeFilters > 0 && <Button size="sm" variant="ghost" icon={<FilterX className="size-3.5" />} onClick={() => setParams(new URLSearchParams(), { replace: true })}>{t('common.clear')}</Button>}
      </div>

      <div className="panel overflow-hidden">
        <div className="max-h-[calc(100vh-280px)] overflow-auto">
          {!loaded && rows.length === 0 ? <div className="p-4"><SkeletonRows rows={10} /></div> : rows.length === 0 ? (
            <EmptyState icon={<ListChecks className="size-5" />} title={t('common.empty')} detail={activeFilters ? 'No request matches these filters.' : undefined}
              action={activeFilters ? <Button size="sm" onClick={() => setParams(new URLSearchParams(), { replace: true })}>{t('common.clear')}</Button> : undefined} />
          ) : (
            <table className="data-table w-full border-separate border-spacing-0">
              <thead>
                <tr>
                  {th('requestId', t('col.request'))}
                  {th('requester', t('col.requester'))}
                  {th('requestType', t('col.type'))}
                  {th('state', t('col.state'))}
                  {th('progress', t('col.progress'))}
                  {th(undefined, t('col.autonomy'))}
                  {th('value', t('col.value'), 'text-right')}
                  {th('slaDueAt', t('col.sla'))}
                  {th('age', t('col.age'))}
                  {th('updatedAt', t('col.updated'))}
                </tr>
              </thead>
              <tbody>
                <AnimatePresence initial={false}>
                  {rows.map((r) => <Row key={r.requestId} r={r} now={now} onOpen={() => navigate(`/requests/${r.requestId}`)} />)}
                </AnimatePresence>
              </tbody>
            </table>
          )}
        </div>
      </div>
      <p className={cx('mt-2 text-[11px] text-subtle')}>Filters are saved in the URL — share or bookmark this view.</p>
    </div>
  )
}
