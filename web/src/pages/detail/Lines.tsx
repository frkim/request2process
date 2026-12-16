import { ArrowLeftRight, Repeat, Split, Table2 } from 'lucide-react'
import type { RequestLine, Step } from '../../api/types'
import { Chip, EmptyState } from '../../components/ui'
import { cx, fmtDate, fmtMoney, fmtNumber, humanize } from '../../utils/format'
import { AVAILABILITY_TONE, LINE_STATUS_TONE } from '../../utils/meta'
import { useLang } from '../../i18n'

function Variance({ requested, contract }: { requested: number | null; contract: number | null }) {
  const lang = useLang()
  if (requested === null || contract === null || contract === 0) return <span className="tabular">{fmtMoney(contract ?? requested, lang)}</span>
  const pct = ((requested - contract) / contract) * 100
  const abs = Math.abs(pct)
  const tone = abs < 0.05 ? 'text-subtle' : abs <= 2 ? 'text-amber-600 dark:text-amber-300' : 'text-rose-600 dark:text-rose-300'
  return (
    <div className="text-right tabular">
      <div className={cx(abs >= 0.05 && 'line-through decoration-1 opacity-70')}>{fmtMoney(requested, lang)}</div>
      <div className="font-medium text-fg">{fmtMoney(contract, lang)}</div>
      {abs >= 0.05 && <div className={cx('text-[10px] font-semibold', tone)}>{pct > 0 ? '+' : ''}{pct.toFixed(1)}%</div>}
    </div>
  )
}

export function LinesTable({ lines, steps }: { lines: RequestLine[]; steps: Step[] }) {
  const lang = useLang()
  if (lines.length === 0) return <EmptyState icon={<Table2 className="size-5" />} title="No lines" detail="This request has no structured lines (status query, claim or service request)." />
  const stepLabel = (id: string | null) => (id ? steps.find((s) => s.stepId === id || s.name === id)?.label ?? id : null)
  const total = lines.reduce((s, l) => s + l.quantity * (l.contractPrice ?? l.requestedPrice ?? 0), 0)
  const counts = lines.reduce<Record<string, number>>((acc, l) => ({ ...acc, [l.status]: (acc[l.status] ?? 0) + 1 }), {})
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-1.5">
        {Object.entries(counts).map(([s, n]) => <Chip key={s} tone={LINE_STATUS_TONE[s as RequestLine['status']]}>{humanize(s)} · {n}</Chip>)}
        <span className="ml-auto text-sm text-muted">Total <span className="font-semibold text-fg tabular">{fmtMoney(total, lang)}</span></span>
      </div>
      <div className="max-h-[560px] overflow-auto rounded-xl ring-1 ring-line">
        <table className="data-table w-full border-separate border-spacing-0">
          <thead>
            <tr>
              <th>#</th><th>Requested</th><th>Resolved</th><th className="text-right">Qty</th><th className="text-right">Price (req. → contract)</th>
              <th>Availability</th><th>Promised</th><th>Site</th><th>Status</th><th>Changed by</th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l) => {
              const changedRef = l.requestedRef && l.resolvedSku && l.requestedRef !== l.resolvedSku
              return (
                <tr key={l.lineNo} className={cx(l.status === 'needs-approval' && 'bg-violet-500/5', l.availability === 'unavailable' && 'bg-rose-500/5')}>
                  <td className="text-xs text-subtle tabular">{l.lineNo}</td>
                  <td className="max-w-[220px]">
                    <div className="font-mono text-[11px] text-muted">{l.requestedRef ?? '—'}</div>
                    <div className="truncate text-xs" title={l.requestedDescription}>{l.requestedDescription}</div>
                  </td>
                  <td className="max-w-[240px]">
                    <div className="flex items-center gap-1 font-mono text-[11px]">
                      <span className={cx(changedRef ? 'text-accent' : 'text-muted')}>{l.resolvedSku ?? '—'}</span>
                      {l.status === 'substituted' && <Repeat className="size-3 text-indigo-500" aria-label="Substituted" />}
                      {l.status === 'reallocated' && <ArrowLeftRight className="size-3 text-sky-500" aria-label="Reallocated" />}
                      {l.status === 'split' && <Split className="size-3 text-sky-500" aria-label="Split" />}
                    </div>
                    <div className="truncate text-xs text-muted" title={l.resolvedDescription ?? ''}>{l.resolvedDescription ?? '—'}</div>
                    <div className="mt-0.5 h-1 w-16 overflow-hidden rounded-full bg-slate-400/20" title={`Confidence ${Math.round(l.confidence * 100)}%`}>
                      <div className={cx('h-full rounded-full', l.confidence >= 0.85 ? 'bg-emerald-500' : l.confidence >= 0.6 ? 'bg-amber-500' : 'bg-rose-500')} style={{ width: `${l.confidence * 100}%` }} />
                    </div>
                  </td>
                  <td className="text-right tabular">{fmtNumber(l.quantity, lang)} <span className="text-[11px] text-subtle">{l.unit}</span></td>
                  <td><Variance requested={l.requestedPrice} contract={l.contractPrice} /></td>
                  <td><Chip tone={AVAILABILITY_TONE[l.availability]} dot>{humanize(l.availability)}</Chip></td>
                  <td className="text-xs whitespace-nowrap">
                    {l.promisedDate ? fmtDate(l.promisedDate, lang) : '—'}
                    {l.requestedDate && l.promisedDate && l.requestedDate < l.promisedDate.slice(0, 10) && <div className="text-[10px] text-amber-600 dark:text-amber-300">req. {fmtDate(l.requestedDate, lang)}</div>}
                  </td>
                  <td className="font-mono text-xs">{l.site ?? '—'}</td>
                  <td>
                    <Chip tone={LINE_STATUS_TONE[l.status]}>{humanize(l.status)}</Chip>
                    {l.note && <div className="mt-0.5 max-w-[200px] truncate text-[10px] text-subtle" title={l.note}>{l.note}</div>}
                  </td>
                  <td className="max-w-[140px] truncate text-[11px] text-subtle">{stepLabel(l.changedByStep) ?? '—'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
