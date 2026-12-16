import { useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AnimatePresence, motion } from 'motion/react'
import { Bot, Boxes, Building2, Database, Factory, Headset, RefreshCw, Truck, Users } from 'lucide-react'
import type { ReactNode } from 'react'
import { endpoints } from '../api/endpoints'
import { useLive } from '../store/live'
import { useT, useLang } from '../i18n'
import { Button, Chip, EmptyState, ErrorState, PageHeader, SkeletonRows, Tabs } from '../components/ui'
import { cx, fmtRelative, humanize } from '../utils/format'
import { useNow } from '../utils/hooks'

const SYSTEM_META: Record<string, { label: string; icon: ReactNode }> = {
  erp: { label: 'ERP (SAP-style)', icon: <Building2 className="size-3.5" /> },
  crm: { label: 'CRM', icon: <Users className="size-3.5" /> },
  wms: { label: 'WMS', icon: <Boxes className="size-3.5" /> },
  itsm: { label: 'ITSM', icon: <Headset className="size-3.5" /> },
  supplier: { label: 'Supplier agent', icon: <Factory className="size-3.5" /> },
  carrier: { label: 'Carrier agent', icon: <Truck className="size-3.5" /> },
}

function cell(v: unknown): string {
  if (v === null || v === undefined || v === '') return '—'
  if (typeof v === 'boolean') return v ? '✓' : '✗'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

export default function Systems() {
  const t = useT()
  const lang = useLang()
  const [params, setParams] = useSearchParams()
  const now = useNow(2000)
  const recent = useLive((s) => s.estateRecent)
  const systemsQ = useQuery({ queryKey: ['estate-systems'], queryFn: endpoints.estateSystems, staleTime: 60000 })
  const systems = useMemo(() => systemsQ.data ?? [], [systemsQ.data])
  const system = params.get('system') ?? systems[0]?.system ?? ''
  const sys = systems.find((s) => s.system === system) ?? systems[0]
  const collection = params.get('collection') && sys?.collections.includes(params.get('collection')!) ? params.get('collection')! : sys?.collections[0] ?? ''
  const dataQ = useQuery({
    queryKey: ['estate', sys?.system, collection],
    queryFn: () => endpoints.estateCollection(sys!.system, collection),
    enabled: !!sys && !!collection,
    refetchInterval: 20000,
  })
  const setSel = (s: string, c?: string) => {
    const n = new URLSearchParams()
    n.set('system', s)
    if (c) n.set('collection', c)
    setParams(n, { replace: true })
  }
  const items = dataQ.data?.items ?? []
  const columns = dataQ.data?.columns ?? []
  const agentCount = items.filter((i) => i._createdByAgent).length

  return (
    <div>
      <PageHeader title={t('systems.title')} subtitle={t('systems.subtitle')} icon={<Database className="size-5" />}
        actions={<Button size="sm" icon={<RefreshCw className={cx('size-3.5', dataQ.isFetching && 'animate-spin')} />} onClick={() => void dataQ.refetch()}>{t('common.refresh')}</Button>} />
      {systemsQ.isLoading ? <div className="panel p-4"><SkeletonRows /></div> : systemsQ.isError ? <div className="panel"><ErrorState error={systemsQ.error} onRetry={() => void systemsQ.refetch()} /></div> : systems.length === 0 ? <div className="panel"><EmptyState title={t('common.empty')} /></div> : (
        <div className="panel overflow-hidden">
          <div className="px-3">
            <Tabs label="Systems" value={sys?.system ?? ''} onChange={(v) => setSel(v)}
              tabs={systems.map((s) => ({ id: s.system, label: s.label ?? SYSTEM_META[s.system]?.label ?? s.system.toUpperCase(), icon: SYSTEM_META[s.system]?.icon }))} />
          </div>
          <div className="flex flex-wrap items-center gap-1.5 border-b border-line px-4 py-2.5">
            {sys?.collections.map((c) => {
              const active = c === collection
              const hot = Object.entries(recent).some(([k, at]) => k.startsWith(`${sys.system}/${c}/`) && now - at < 10000)
              return (
                <button key={c} type="button" onClick={() => setSel(sys.system, c)}
                  className={cx('relative rounded-lg px-3 py-1 text-xs font-medium ring-1 transition-all', active ? 'bg-indigo-500/12 text-accent ring-indigo-500/35' : 'text-muted ring-line hover:text-fg')}>
                  {humanize(c)}
                  {hot && <span className="absolute -top-1 -right-1 flex size-2.5"><span className="ping absolute inline-flex size-full rounded-full bg-emerald-400" /><span className="relative inline-flex size-2.5 rounded-full bg-emerald-500" /></span>}
                </button>
              )
            })}
            <span className="ml-auto flex items-center gap-2 text-[11px] text-subtle">
              {agentCount > 0 && <Chip tone="success"><Bot className="size-3" />{agentCount} {t('systems.createdByAgent')}</Chip>}
              <span className="tabular">{items.length} records</span>
            </span>
          </div>
          <div className="max-h-[calc(100vh-300px)] overflow-auto">
            {dataQ.isLoading ? <div className="p-4"><SkeletonRows rows={10} /></div> : dataQ.isError ? <ErrorState error={dataQ.error} onRetry={() => void dataQ.refetch()} /> : items.length === 0 ? <EmptyState title={t('common.empty')} /> : (
              <table className="data-table w-full border-separate border-spacing-0 font-mono">
                <thead>
                  <tr>
                    <th className="font-sans">&nbsp;</th>
                    {columns.map((c) => <th key={c.key} className="font-sans" title={c.key}>{c.label}</th>)}
                    <th className="font-sans">Updated</th>
                  </tr>
                </thead>
                <tbody>
                  <AnimatePresence initial={false}>
                    {items.map((it) => {
                      const changedAt = recent[`${sys?.system}/${collection}/${it._id}`]
                      const fresh = changedAt !== undefined && now - changedAt < 6000
                      return (
                        <motion.tr key={it._id} layout="position" initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                          className={cx(it._createdByAgent && 'agent-row', fresh && 'agent-row-new')}>
                          <td className="w-8">
                            {it._createdByAgent ? <span title={t('systems.createdByAgent')} className="grid size-5 place-items-center rounded-md bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"><Bot className="size-3" /></span> : null}
                          </td>
                          {columns.map((c) => {
                            const v = cell(it[c.key])
                            return <td key={c.key} className="max-w-[240px] truncate text-[12px]" title={v}>{v}</td>
                          })}
                          <td className="text-[11px] whitespace-nowrap text-subtle">
                            {fmtRelative(it._updatedAt, now, lang)}
                            {it._createdByAgent && <Chip tone="success" className="ml-1.5 font-sans">{t('systems.createdByAgent')}</Chip>}
                          </td>
                        </motion.tr>
                      )
                    })}
                  </AnimatePresence>
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
