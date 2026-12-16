import { motion } from 'motion/react'
import { AlertTriangle, BadgeEuro, Ban, Boxes, Copy, CreditCard, FileQuestion, FileWarning, Hash, Package, ShieldAlert, ShieldQuestion, Truck, Wrench, Search } from 'lucide-react'
import type { Finding } from '../../api/types'
import { Chip, EmptyState } from '../../components/ui'
import { cx, humanize } from '../../utils/format'
import { SEVERITY_RANK, SEVERITY_TONE, TONE } from '../../utils/meta'
import { fadeUp, staggerContainer } from '../../utils/motion'

function typeIcon(t: Finding['type']) {
  const c = 'size-4'
  switch (t) {
    case 'price_variance': return <BadgeEuro className={c} />
    case 'credit_limit': return <CreditCard className={c} />
    case 'stock_shortfall': return <Boxes className={c} />
    case 'missing_data': return <FileQuestion className={c} />
    case 'reference_mismatch': return <Hash className={c} />
    case 'discontinued_item': return <Ban className={c} />
    case 'safety': return <ShieldAlert className={c} />
    case 'unverified_requester': return <ShieldQuestion className={c} />
    case 'duplicate': return <Copy className={c} />
    case 'technical': return <Wrench className={c} />
    case 'packaging_unit': return <Package className={c} />
    case 'evidence': return <Search className={c} />
    case 'order_status': return <Truck className={c} />
    case 'supplier_delay': return <FileWarning className={c} />
    default: return <AlertTriangle className={c} />
  }
}

function fmtVal(v: unknown): string {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

export function FindingsList({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) return <EmptyState icon={<ShieldAlert className="size-5" />} title="No findings" detail="Validation, availability and safety checks raised nothing." />
  const sorted = [...findings].sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity])
  return (
    <motion.div variants={staggerContainer} initial="hidden" animate="show" className="grid gap-3 md:grid-cols-2">
      {sorted.map((f) => {
        const tone = SEVERITY_TONE[f.severity]
        return (
          <motion.article key={f.findingId} variants={fadeUp} className={cx('relative overflow-hidden rounded-xl border p-4', f.severity === 'critical' ? 'border-rose-500/50 bg-rose-500/8' : 'border-line bg-surface-2/60')}>
            <span className="absolute top-0 bottom-0 left-0 w-1" style={{ background: TONE[tone].hex }} />
            <div className="flex items-start gap-3">
              <span className={cx('grid size-8 shrink-0 place-items-center rounded-lg', TONE[tone].soft, TONE[tone].text)}>{typeIcon(f.type)}</span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-sm font-semibold">{humanize(f.type)}</span>
                  <Chip tone={tone} className="uppercase">{f.severity}</Chip>
                  {f.lineNo !== null && <Chip tone="neutral">Line {f.lineNo}</Chip>}
                </div>
                <p className="mt-1 text-sm text-muted">{f.message}</p>
                {Object.keys(f.data ?? {}).length > 0 && (
                  <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 rounded-lg bg-elevated/60 p-2 text-[11px] ring-1 ring-line">
                    {Object.entries(f.data).slice(0, 8).map(([k, v]) => (
                      <div key={k} className="min-w-0">
                        <dt className="text-subtle">{k}</dt>
                        <dd className="truncate font-mono text-fg" title={fmtVal(v)}>{fmtVal(v)}</dd>
                      </div>
                    ))}
                  </dl>
                )}
                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-subtle">
                  <span>raised by <span className="font-mono">{f.raisedBy}</span></span>
                  {f.resolution && <Chip tone="success">Resolution: {f.resolution}</Chip>}
                </div>
              </div>
            </div>
          </motion.article>
        )
      })}
    </motion.div>
  )
}
