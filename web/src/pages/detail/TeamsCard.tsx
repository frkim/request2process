import { useState, type ReactNode } from 'react'
import { Braces, MessageSquareText, MoreHorizontal, Image as ImageIcon } from 'lucide-react'
import { JsonView } from '../../components/JsonView'
import { EmptyState, Segmented } from '../../components/ui'
import { cx } from '../../utils/format'
import type { ApprovalInfo } from '../../api/types'

type El = Record<string, unknown> & { type?: string }

const str = (v: unknown): string => (typeof v === 'string' ? v : v === undefined || v === null ? '' : String(v))
const arr = (v: unknown): El[] => (Array.isArray(v) ? (v as El[]) : [])

function inline(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|_[^_]+_)/g)
  return parts.map((p, i) => {
    if (p.startsWith('**') && p.endsWith('**')) return <strong key={i}>{p.slice(2, -2)}</strong>
    if (p.startsWith('_') && p.endsWith('_') && p.length > 2) return <em key={i}>{p.slice(1, -1)}</em>
    return <span key={i}>{p}</span>
  })
}

const SIZE: Record<string, string> = { small: 'text-[11px]', default: 'text-[13px]', medium: 'text-[15px]', large: 'text-[18px]', extralarge: 'text-[22px]' }
const COLOR: Record<string, string> = {
  default: 'text-[#242424] dark:text-[#e8e8e8]', dark: 'text-[#242424]', light: 'text-white', accent: 'text-[#5b5fc7] dark:text-[#9ea2ff]',
  good: 'text-[#0e7a0d] dark:text-[#54b054]', warning: 'text-[#bc4b09] dark:text-[#f8a05c]', attention: 'text-[#c4314b] dark:text-[#f1707b]',
}

function Element({ el }: { el: El }): ReactNode {
  const spacing = cx(el.separator ? 'mt-2 border-t border-black/10 pt-2 dark:border-white/10' : el.spacing === 'none' ? 'mt-0' : el.spacing === 'large' || el.spacing === 'extraLarge' ? 'mt-4' : 'mt-2', 'first:mt-0')
  switch (el.type) {
    case 'TextBlock':
      return (
        <p className={cx(spacing, SIZE[str(el.size).toLowerCase()] ?? SIZE.default, COLOR[str(el.color).toLowerCase()] ?? COLOR.default,
          el.weight === 'bolder' && 'font-semibold', el.isSubtle ? 'opacity-70' : '', el.wrap === false && 'truncate', 'whitespace-pre-wrap')}>
          {inline(str(el.text))}
        </p>
      )
    case 'RichTextBlock':
      return <p className={cx(spacing, 'text-[13px]')}>{arr(el.inlines).map((i, k) => <span key={k} className={cx(i.weight === 'bolder' && 'font-semibold', COLOR[str(i.color).toLowerCase()])}>{typeof i === 'string' ? i : str(i.text)}</span>)}</p>
    case 'FactSet':
      return (
        <dl className={cx(spacing, 'grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px]')}>
          {arr(el.facts).map((f, i) => (
            <div key={i} className="contents">
              <dt className="font-semibold">{str(f.title)}</dt>
              <dd className="opacity-90">{inline(str(f.value))}</dd>
            </div>
          ))}
        </dl>
      )
    case 'ColumnSet':
      return (
        <div className={cx(spacing, 'flex gap-3')}>
          {arr(el.columns).map((c, i) => (
            <div key={i} className={cx('min-w-0', c.width === 'auto' ? 'shrink-0' : 'flex-1')}>
              {arr(c.items).map((it, j) => <Element key={j} el={it} />)}
            </div>
          ))}
        </div>
      )
    case 'Container':
      return (
        <div className={cx(spacing, el.style === 'emphasis' && 'rounded-md bg-black/[0.04] p-2.5 dark:bg-white/[0.06]', el.style === 'good' && 'rounded-md bg-emerald-500/10 p-2.5', el.style === 'attention' && 'rounded-md bg-rose-500/10 p-2.5', el.style === 'warning' && 'rounded-md bg-amber-500/10 p-2.5', el.style === 'accent' && 'rounded-md bg-indigo-500/10 p-2.5')}>
          {arr(el.items).map((it, j) => <Element key={j} el={it} />)}
        </div>
      )
    case 'Image':
      return <div className={cx(spacing, 'grid h-12 w-12 place-items-center rounded-md bg-black/5 dark:bg-white/10')} title={str(el.altText) || 'image'}><ImageIcon className="size-4 opacity-50" /></div>
    case 'Table':
      return (
        <table className={cx(spacing, 'w-full border-collapse text-[12px]')}>
          <tbody>
            {arr(el.rows).map((r, i) => (
              <tr key={i} className={cx('border-b border-black/10 dark:border-white/10', i === 0 && el.firstRowAsHeader !== false && 'font-semibold')}>
                {arr(r.cells).map((c, j) => <td key={j} className="px-1.5 py-1 align-top">{arr(c.items).map((it, k) => <Element key={k} el={it} />)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      )
    case 'Input.Text':
      return (
        <div className={spacing}>
          {!!el.label && <p className="mb-1 text-[12px] font-semibold">{str(el.label)}</p>}
          <div className={cx('rounded-md border border-black/20 bg-white px-2 py-1.5 text-[12px] text-black/50 dark:border-white/20 dark:bg-[#1f1f1f] dark:text-white/50', el.isMultiline ? 'h-14' : '')}>{str(el.placeholder) || ' '}</div>
        </div>
      )
    case 'Input.ChoiceSet':
      return (
        <div className={cx(spacing, 'space-y-1 text-[12px]')}>
          {!!el.label && <p className="font-semibold">{str(el.label)}</p>}
          {arr(el.choices).map((c, i) => <label key={i} className="flex items-center gap-2"><span className="size-3 rounded-full border border-black/40 dark:border-white/40" />{str(c.title)}</label>)}
        </div>
      )
    case 'ActionSet':
      return <Actions actions={arr(el.actions)} />
    default:
      return <p className={cx(spacing, 'font-mono text-[11px] opacity-60')}>[{str(el.type) || 'unknown'}]</p>
  }
}

function Actions({ actions }: { actions: El[] }) {
  const [shown, setShown] = useState<number | null>(null)
  if (actions.length === 0) return null
  return (
    <div className="mt-3">
      <div className="flex flex-wrap gap-2">
        {actions.map((a, i) => (
          <button key={i} type="button" onClick={() => a.type === 'Action.ShowCard' && setShown(shown === i ? null : i)}
            className={cx('rounded-md px-3 py-1.5 text-[13px] font-semibold ring-1 transition-colors',
              a.style === 'positive' ? 'bg-[#5b5fc7] text-white ring-[#5b5fc7] hover:bg-[#4f52b2]' : a.style === 'destructive' ? 'text-[#c4314b] ring-black/20 hover:bg-rose-500/10 dark:ring-white/20' : 'text-[#242424] ring-black/20 hover:bg-black/5 dark:text-white dark:ring-white/20 dark:hover:bg-white/10')}
            title="Preview only — decisions are taken from the action bar">
            {str(a.title) || str(a.type)}
          </button>
        ))}
      </div>
      {shown !== null && actions[shown]?.card !== undefined && (
        <div className="mt-2 rounded-md border border-black/10 p-3 dark:border-white/10"><CardBody card={actions[shown].card as El} /></div>
      )}
    </div>
  )
}

function CardBody({ card }: { card: El }) {
  return (
    <div>
      {arr(card.body).map((el, i) => <Element key={i} el={el} />)}
      <Actions actions={arr(card.actions)} />
    </div>
  )
}

export function TeamsCard({ approval }: { approval: ApprovalInfo | null }) {
  const [mode, setMode] = useState<'card' | 'json'>('card')
  if (!approval || !approval.card || Object.keys(approval.card).length === 0) {
    return <EmptyState icon={<MessageSquareText className="size-5" />} title="No Teams card" detail="An Adaptive Card is sent to the approver group in Teams when the request needs a human decision." />
  }
  const card = approval.card as El
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <p className="text-xs text-muted">Sent to <span className="font-medium text-fg">{approval.approverGroup}</span>{approval.reassignedTo ? ` · reassigned to ${approval.reassignedTo}` : ''}{approval.reminderSent ? ' · reminder sent' : ''}</p>
        <Segmented size="sm" label="View" value={mode} onChange={setMode} options={[{ value: 'card', label: 'Preview', icon: <MessageSquareText className="size-3.5" /> }, { value: 'json', label: 'JSON', icon: <Braces className="size-3.5" /> }]} />
      </div>
      {mode === 'json' ? <JsonView value={card} defaultOpen={3} className="max-h-[560px]" /> : (
        <div className="overflow-hidden rounded-xl bg-[#f5f5f5] ring-1 ring-black/10 dark:bg-[#1f1f1f] dark:ring-white/10">
          <div className="flex items-center gap-2 bg-[#5b5fc7] px-4 py-2 text-white">
            <svg viewBox="0 0 24 24" className="size-4" aria-hidden><rect x="2" y="5" width="13" height="14" rx="2" fill="currentColor" opacity="0.9" /><text x="8.5" y="15.5" fontSize="9" fontWeight="700" textAnchor="middle" fill="#5b5fc7">T</text><circle cx="19" cy="8" r="3" fill="currentColor" opacity="0.7" /></svg>
            <span className="text-sm font-semibold">Microsoft Teams</span>
            <span className="text-xs opacity-80">· Order management approvals</span>
            <MoreHorizontal className="ml-auto size-4 opacity-80" />
          </div>
          <div className="flex gap-3 p-4">
            <div className="logo-mark grid size-8 shrink-0 place-items-center rounded-full text-[11px] font-bold text-white">R2P</div>
            <div className="min-w-0 flex-1">
              <p className="mb-1 text-[12px] text-[#616161] dark:text-[#adadad]"><span className="font-semibold text-[#242424] dark:text-white">Request2Process</span> <span className="rounded bg-black/5 px-1 text-[10px] dark:bg-white/10">App</span></p>
              <div className="max-w-[560px] rounded-lg bg-white p-4 shadow-sm ring-1 ring-black/5 dark:bg-[#292929] dark:ring-white/5">
                <CardBody card={card} />
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
