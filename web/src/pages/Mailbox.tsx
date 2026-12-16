import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowDownLeft, ArrowUpRight, Inbox, Mail, Search } from 'lucide-react'
import { useLive } from '../store/live'
import { useT, useLang } from '../i18n'
import { Chip, EmptyState, PageHeader, Segmented, SkeletonRows } from '../components/ui'
import { cx, fmtDateTime, fmtRelative, humanize } from '../utils/format'
import { useNow } from '../utils/hooks'
import type { ThreadMessage } from '../api/types'

const KIND_TONE: Record<ThreadMessage['kind'], 'neutral' | 'success' | 'waiting' | 'warning' | 'info' | 'accent'> = {
  request: 'info', reply: 'success', clarification: 'waiting', reminder: 'warning', holding: 'accent', escalation: 'warning',
}

function Lang({ code }: { code: string }) {
  return <span className="rounded bg-surface-2 px-1 py-px font-mono text-[10px] font-semibold text-muted uppercase ring-1 ring-line" title={`Language: ${code}`}>{code}</span>
}

export default function Mailbox() {
  const t = useT()
  const lang = useLang()
  const mails = useLive((s) => s.mailbox)
  const loaded = useLive((s) => s.mailboxLoaded)
  const now = useNow(15000)
  const [filter, setFilter] = useState<'all' | 'inbound' | 'outbound'>('all')
  const [q, setQ] = useState('')
  const [sel, setSel] = useState<string | null>(null)
  const list = useMemo(() => mails.filter((m) => (filter === 'all' || m.direction === filter)
    && (!q || `${m.subject} ${m.from} ${m.to} ${m.body} ${m.requestId ?? ''}`.toLowerCase().includes(q.toLowerCase()))), [mails, filter, q])
  const current = list.find((m) => m.messageId === sel) ?? list[0] ?? null

  return (
    <div>
      <PageHeader title={t('mailbox.title')} subtitle={t('mailbox.subtitle')} icon={<Mail className="size-5" />}
        actions={<Segmented label="Direction" value={filter} onChange={setFilter} size="sm" options={[
          { value: 'all', label: t('common.all') },
          { value: 'inbound', label: t('mailbox.inbound'), icon: <ArrowDownLeft className="size-3.5" /> },
          { value: 'outbound', label: t('mailbox.outbound'), icon: <ArrowUpRight className="size-3.5" /> },
        ]} />} />
      <div className="panel grid min-h-[calc(100vh-220px)] overflow-hidden lg:grid-cols-[380px_1fr]">
        <div className="flex min-h-0 flex-col border-b border-line lg:border-r lg:border-b-0">
          <div className="relative p-3">
            <Search className="pointer-events-none absolute top-1/2 left-6 size-4 -translate-y-1/2 text-subtle" />
            <input type="search" className="input pl-9" placeholder={t('common.search')} value={q} onChange={(e) => setQ(e.target.value)} aria-label={t('common.search')} />
          </div>
          <ul className="max-h-[calc(100vh-300px)] flex-1 overflow-y-auto" role="listbox" aria-label="Messages">
            {!loaded && <li className="p-3"><SkeletonRows rows={8} /></li>}
            {loaded && list.length === 0 && <li><EmptyState icon={<Inbox className="size-5" />} title={t('common.empty')} /></li>}
            <AnimatePresence initial={false}>
              {list.map((m) => {
                const active = current?.messageId === m.messageId
                return (
                  <motion.li key={m.messageId} layout initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }} role="option" aria-selected={active}>
                    <button type="button" onClick={() => setSel(m.messageId)}
                      className={cx('relative flex w-full gap-3 border-b border-line px-4 py-3 text-left transition-colors', active ? 'bg-indigo-500/10' : 'hover:bg-surface-2')}>
                      {active && <motion.span layoutId="mail-sel" className="absolute top-0 bottom-0 left-0 w-0.5 bg-accent-gradient" />}
                      <span className={cx('mt-0.5 grid size-7 shrink-0 place-items-center rounded-full', m.direction === 'inbound' ? 'bg-sky-500/12 text-sky-600 dark:text-sky-300' : 'bg-emerald-500/12 text-emerald-600 dark:text-emerald-300')}>
                        {m.direction === 'inbound' ? <ArrowDownLeft className="size-3.5" /> : <ArrowUpRight className="size-3.5" />}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-1.5">
                          <span className="truncate text-xs font-semibold">{m.direction === 'inbound' ? m.from : m.to}</span>
                          <span className="ml-auto shrink-0 text-[10px] text-subtle">{fmtRelative(m.at, now, lang)}</span>
                        </span>
                        <span className="block truncate text-sm">{m.subject}</span>
                        <span className="mt-1 flex items-center gap-1.5">
                          <Chip tone={KIND_TONE[m.kind]}>{humanize(m.kind)}</Chip>
                          <Lang code={m.language} />
                          {m.requestId && <span className="truncate font-mono text-[10px] text-accent">{m.requestId}</span>}
                        </span>
                      </span>
                    </button>
                  </motion.li>
                )
              })}
            </AnimatePresence>
          </ul>
        </div>
        <div className="min-w-0 p-6">
          {!current ? <EmptyState icon={<Mail className="size-5" />} title={t('mailbox.select')} /> : (
            <motion.article key={current.messageId} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
              <div className="flex flex-wrap items-center gap-2">
                <Chip tone={current.direction === 'inbound' ? 'info' : 'success'}>{current.direction === 'inbound' ? t('mailbox.inbound') : t('mailbox.outbound')}</Chip>
                <Chip tone={KIND_TONE[current.kind]}>{humanize(current.kind)}</Chip>
                <Lang code={current.language} />
                {current.requestId && <Link to={`/requests/${current.requestId}?tab=messages`} className="ml-auto font-mono text-xs text-accent hover:underline">{current.requestId} →</Link>}
              </div>
              <h2 className="mt-3 text-xl font-semibold">{current.subject}</h2>
              <dl className="mt-3 grid grid-cols-[60px_1fr] gap-y-1 text-xs">
                <dt className="text-subtle">From</dt><dd>{current.from}</dd>
                <dt className="text-subtle">To</dt><dd>{current.to}</dd>
                <dt className="text-subtle">Date</dt><dd>{fmtDateTime(current.at, lang)}</dd>
              </dl>
              <div className="mt-5 rounded-2xl bg-surface-2 p-5 text-sm leading-relaxed whitespace-pre-wrap ring-1 ring-line">{current.body}</div>
            </motion.article>
          )}
        </div>
      </div>
    </div>
  )
}
