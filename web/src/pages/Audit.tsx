import { Fragment, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import { Bot, Check, ChevronRight, Cog, Download, Link2, ScrollText, Search, ShieldAlert, ShieldCheck, UserRound } from 'lucide-react'
import { endpoints } from '../api/endpoints'
import { useT, useLang } from '../i18n'
import { Button, Chip, EmptyState, ErrorState, PageHeader, Panel, SkeletonRows, Tabs } from '../components/ui'
import { JsonView } from '../components/JsonView'
import { cx, fmtDateTime, fmtMoney, shortHash } from '../utils/format'
import type { AuditRecord } from '../api/types'

function ActorIcon({ t }: { t: AuditRecord['actorType'] }) {
  if (t === 'human') return <UserRound className="size-3.5 text-indigo-500" />
  if (t === 'agent') return <Bot className="size-3.5 text-sky-500" />
  return <Cog className="size-3.5 text-slate-400" />
}

function AuditTrail() {
  const t = useT()
  const lang = useLang()
  const [params, setParams] = useSearchParams()
  const requestId = params.get('requestId') ?? ''
  const [open, setOpen] = useState<number | null>(null)
  const q = useQuery({ queryKey: ['audit', requestId], queryFn: () => endpoints.audit(requestId || undefined), refetchInterval: 10000 })
  const records = q.data?.records ?? []
  const exportJson = () => {
    const blob = new Blob([JSON.stringify(q.data ?? {}, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `audit${requestId ? `-${requestId}` : ''}.json`
    a.click()
    URL.revokeObjectURL(url)
  }
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative w-72">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-subtle" />
          <input className="input pl-9 font-mono" placeholder={t('audit.filter')} value={requestId} aria-label={t('audit.filter')}
            onChange={(e) => { const n = new URLSearchParams(params); if (e.target.value) n.set('requestId', e.target.value); else n.delete('requestId'); setParams(n, { replace: true }) }} />
        </div>
        {q.data && (
          <motion.span initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}>
            {q.data.chainValid
              ? <Chip tone="success" className="h-7 px-3 text-xs"><ShieldCheck className="size-3.5" />{t('audit.chainValid')}</Chip>
              : <Chip tone="danger" className="h-7 px-3 text-xs"><ShieldAlert className="size-3.5" />{t('audit.chainBroken')}</Chip>}
          </motion.span>
        )}
        <span className="text-xs text-subtle tabular">{records.length} records</span>
        <Button size="sm" className="ml-auto" icon={<Download className="size-3.5" />} onClick={exportJson} disabled={!q.data}>Export JSON</Button>
      </div>
      <div className="max-h-[calc(100vh-320px)] overflow-auto rounded-xl ring-1 ring-line">
        {q.isLoading ? <div className="p-4"><SkeletonRows rows={10} /></div> : q.isError ? <ErrorState error={q.error} onRetry={() => void q.refetch()} /> : records.length === 0 ? <EmptyState icon={<ScrollText className="size-5" />} title={t('common.empty')} /> : (
          <table className="data-table w-full border-separate border-spacing-0">
            <thead><tr><th>#</th><th>Time</th><th>Request</th><th>Actor</th><th>Action</th><th>Detail</th><th>Hash chain</th></tr></thead>
            <tbody>
              {records.map((r, i) => {
                const linked = i < records.length - 1 ? records[i + 1].hash === r.prevHash : true
                return (
                  <Fragment key={r.seq}>
                    <tr className="cursor-pointer" onClick={() => setOpen(open === r.seq ? null : r.seq)}>
                      <td className="font-mono text-[11px] text-subtle tabular">
                        <span className="inline-flex items-center gap-1"><ChevronRight className={cx('size-3 transition-transform', open === r.seq && 'rotate-90')} />{r.seq}</span>
                      </td>
                      <td className="text-[11px] whitespace-nowrap text-muted">{fmtDateTime(r.at, lang)}</td>
                      <td>{r.requestId ? <Link onClick={(e) => e.stopPropagation()} to={`/requests/${r.requestId}`} className="font-mono text-[11px] text-accent hover:underline">{r.requestId}</Link> : <span className="text-subtle">—</span>}</td>
                      <td><span className="flex items-center gap-1.5 text-xs"><ActorIcon t={r.actorType} /><span className="font-mono">{r.actorId}</span></span></td>
                      <td><Chip tone={r.actorType === 'human' ? 'accent' : r.actorType === 'agent' ? 'info' : 'neutral'}>{r.action}</Chip></td>
                      <td className="max-w-[360px]">
                        <p className="truncate text-xs" title={r.detail}>{r.detail}</p>
                        {r.reason && <p className="truncate text-[11px] text-subtle">reason: {r.reason}</p>}
                      </td>
                      <td>
                        <span className="flex items-center gap-1 font-mono text-[10px] text-subtle" title={`prev ${r.prevHash}\nhash ${r.hash}`}>
                          {linked ? <Link2 className="size-3 text-emerald-500" /> : <ShieldAlert className="size-3 text-rose-500" />}
                          {shortHash(r.hash, 6)}
                        </span>
                      </td>
                    </tr>
                    {open === r.seq && (
                      <tr><td colSpan={7} className="bg-surface-2/60">
                        <div className="grid gap-3 p-2 lg:grid-cols-2">
                          <div className="space-y-1 font-mono text-[11px]">
                            <p><span className="text-subtle">prevHash</span> {r.prevHash}</p>
                            <p><span className="text-subtle">hash&nbsp;&nbsp;&nbsp;&nbsp;</span> {r.hash}</p>
                          </div>
                          {r.inputs ? <JsonView value={r.inputs} className="max-h-64" /> : <p className="text-xs text-subtle">No inputs recorded.</p>}
                        </div>
                      </td></tr>
                    )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

function ConfigView() {
  const lang = useLang()
  const q = useQuery({ queryKey: ['config'], queryFn: endpoints.config })
  if (q.isLoading) return <SkeletonRows rows={8} />
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  const c = q.data
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        {c.profiles.map((p) => (
          <div key={p.id} className={cx('rounded-2xl border p-4', p.id === c.activeProfile ? 'border-indigo-500/50 bg-indigo-500/8' : 'border-line bg-surface-2/60')}>
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold">{p.label}</span>
              {p.id === c.activeProfile && <Chip tone="accent"><Check className="size-3" />Active</Chip>}
            </div>
            <p className="mt-0.5 font-mono text-[11px] text-subtle">{p.id} · v{p.version}</p>
            <p className="mt-2 text-xs text-muted">{p.description}</p>
            <div className="mt-2 flex flex-wrap gap-1"><Chip tone="waiting">{p.autonomyCeiling}</Chip><Chip tone="neutral">{p.compliance}</Chip><Chip tone="info">tone: {p.requesterTone}</Chip></div>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
              <div><dt className="text-subtle">Autonomous ≤</dt><dd className="font-semibold tabular">{fmtMoney(p.thresholds.autonomousMaxValue, lang)}</dd></div>
              <div><dt className="text-subtle">Simple approval ≤</dt><dd className="font-semibold tabular">{fmtMoney(p.thresholds.simpleApprovalMaxValue, lang)}</dd></div>
              <div><dt className="text-subtle">Price variance (simple)</dt><dd className="font-semibold tabular">{p.thresholds.maxPriceVariancePctSimple}%</dd></div>
              <div><dt className="text-subtle">Min. extraction conf.</dt><dd className="font-semibold tabular">{Math.round(p.thresholds.minExtractionConfidence * 100)}%</dd></div>
            </dl>
          </div>
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title={`Domain pack · ${c.pack.id}`} subtitle={`v${c.pack.version} · languages ${c.pack.languages.join(', ')}`}>
          <p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Request types</p>
          <div className="mb-3 flex flex-wrap gap-1">{c.pack.requestTypes.map((r) => <Chip key={r} tone="accent">{r}</Chip>)}</div>
          <p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Required capabilities</p>
          <div className="mb-3 flex flex-wrap gap-1">{c.pack.requiredCapabilities.map((r) => <Chip key={r} tone="info" className="font-mono">{r}</Chip>)}</div>
          <p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Optional capabilities</p>
          <div className="flex flex-wrap gap-1">{c.pack.optionalCapabilities.map((r) => <Chip key={r} tone="neutral" className="font-mono">{r}</Chip>)}</div>
        </Panel>
        <Panel title="Capability bindings" subtitle="Capability → adapter in this deployment">
          <div className="max-h-72 overflow-auto rounded-xl ring-1 ring-line">
            <table className="data-table w-full border-separate border-spacing-0">
              <thead><tr><th>Capability</th><th>Binding</th></tr></thead>
              <tbody>{Object.entries(c.bindings).map(([k, v]) => <tr key={k}><td className="font-mono text-xs">{k}</td><td className="font-mono text-xs text-muted">{v}</td></tr>)}</tbody>
            </table>
          </div>
        </Panel>
        <Panel title={`Policy · v${c.policy.version}`} subtitle={<span className="font-mono">{c.policy.hash}</span>}>
          <JsonView value={c.policy.document} defaultOpen={2} className="max-h-[420px]" />
        </Panel>
        <Panel title={`Compliance · ${c.compliance.id}`} subtitle={`v${c.compliance.version}`}>
          <p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Ceilings</p>
          <JsonView value={c.compliance.ceilings} className="mb-3 max-h-48" />
          <p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Requirements</p>
          <JsonView value={c.compliance.requirements} className="max-h-48" />
        </Panel>
      </div>
      <p className="text-xs text-subtle">Read only — configuration changes go through the repository.</p>
    </div>
  )
}

export default function Audit() {
  const t = useT()
  const [tab, setTab] = useState<'trail' | 'config'>('trail')
  return (
    <div>
      <PageHeader title={t('audit.title')} subtitle={t('audit.subtitle')} icon={<ScrollText className="size-5" />} />
      <div className="panel">
        <div className="px-3"><Tabs label="Audit sections" value={tab} onChange={setTab} tabs={[{ id: 'trail', label: t('audit.trail'), icon: <ScrollText className="size-3.5" /> }, { id: 'config', label: t('audit.config'), icon: <Cog className="size-3.5" /> }]} /></div>
        <div className="p-4">{tab === 'trail' ? <AuditTrail /> : <ConfigView />}</div>
      </div>
    </div>
  )
}
