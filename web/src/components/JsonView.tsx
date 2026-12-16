import { useState } from 'react'
import { ChevronRight } from 'lucide-react'
import { cx } from '../utils/format'

function Leaf({ value }: { value: unknown }) {
  if (value === null) return <span className="text-slate-400">null</span>
  if (typeof value === 'string') return <span className="text-emerald-600 dark:text-emerald-300">"{value}"</span>
  if (typeof value === 'number') return <span className="text-sky-600 dark:text-sky-300">{value}</span>
  if (typeof value === 'boolean') return <span className="text-violet-600 dark:text-violet-300">{String(value)}</span>
  return <span>{String(value)}</span>
}

function Node({ name, value, depth, defaultOpen }: { name?: string; value: unknown; depth: number; defaultOpen: number }) {
  const [open, setOpen] = useState(depth < defaultOpen)
  const isObj = value !== null && typeof value === 'object'
  const label = name !== undefined && <span className="text-indigo-600 dark:text-indigo-300">{name}: </span>
  if (!isObj) {
    return <div className="pl-4">{label}<Leaf value={value} /></div>
  }
  const entries = Array.isArray(value) ? value.map((v, i) => [String(i), v] as const) : Object.entries(value as Record<string, unknown>)
  const brackets = Array.isArray(value) ? ['[', ']'] : ['{', '}']
  return (
    <div className={cx(depth > 0 && 'pl-4')}>
      <button type="button" onClick={() => setOpen((o) => !o)} className="inline-flex items-center gap-0.5 hover:text-accent" aria-expanded={open}>
        <ChevronRight className={cx('size-3 transition-transform', open && 'rotate-90')} />
        {label}
        <span className="text-subtle">{brackets[0]}{!open && <span> {entries.length} {Array.isArray(value) ? 'items' : 'keys'} {brackets[1]}</span>}</span>
      </button>
      {open && (
        <>
          {entries.map(([k, v]) => <Node key={k} name={Array.isArray(value) ? undefined : k} value={v} depth={depth + 1} defaultOpen={defaultOpen} />)}
          <div className="pl-4 text-subtle">{brackets[1]}</div>
        </>
      )}
    </div>
  )
}

export function JsonView({ value, defaultOpen = 2, className }: { value: unknown; defaultOpen?: number; className?: string }) {
  return (
    <div className={cx('overflow-auto rounded-xl bg-surface-2 p-3 font-mono text-[12px] leading-relaxed ring-1 ring-line', className)}>
      <Node value={value} depth={0} defaultOpen={defaultOpen} />
    </div>
  )
}
