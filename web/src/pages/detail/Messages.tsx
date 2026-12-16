import { motion } from 'motion/react'
import { ArrowDownLeft, ArrowUpRight, FileText, Mail, Paperclip } from 'lucide-react'
import type { Attachment, RequestDetail } from '../../api/types'
import { Chip, EmptyState } from '../../components/ui'
import { cx, fmtDateTime, humanize } from '../../utils/format'
import { useLang } from '../../i18n'

function splitRow(line: string): string[] | null {
  for (const sep of ['|', '\t', ';']) {
    if (line.includes(sep)) {
      const cells = line.split(sep).map((c) => c.trim())
      const trimmed = sep === '|' ? cells.filter((_, i) => !((i === 0 || i === cells.length - 1) && cells[i] === '')) : cells
      if (trimmed.length >= 3) return trimmed
    }
  }
  return null
}

function parseDocument(text: string) {
  const lines = text.replace(/\r/g, '').split('\n')
  const parsed = lines.map((l) => ({ raw: l, cells: /^[\s|:-]+$/.test(l) && l.includes('-') ? null : splitRow(l), separator: /^[\s|:-]+$/.test(l) && l.includes('-') }))
  const tableIdx = parsed.map((p, i) => (p.cells ? i : -1)).filter((i) => i >= 0)
  if (tableIdx.length < 3) return { before: lines, header: null as string[] | null, rows: [] as string[][], after: [] as string[] }
  const first = tableIdx[0]
  const last = tableIdx[tableIdx.length - 1]
  const tableRows = parsed.slice(first, last + 1).filter((p) => p.cells).map((p) => p.cells as string[])
  return {
    before: lines.slice(0, first),
    header: tableRows[0],
    rows: tableRows.slice(1),
    after: lines.slice(last + 1),
  }
}

export function PaperDocument({ attachment }: { attachment: Attachment }) {
  const doc = parseDocument(attachment.text ?? '')
  const pages = Math.max(1, attachment.pages ?? 1)
  const perPage = doc.rows.length ? Math.ceil(doc.rows.length / pages) : 0
  const pageRows = Array.from({ length: pages }, (_, i) => doc.rows.slice(i * perPage, (i + 1) * perPage))
  return (
    <div className="space-y-6">
      {pageRows.map((rows, p) => (
        <motion.div key={p} initial={{ opacity: 0, y: 16, rotate: -0.4 }} animate={{ opacity: 1, y: 0, rotate: 0 }} transition={{ delay: p * 0.12, type: 'spring', stiffness: 200, damping: 24 }}
          className="paper mx-auto w-full max-w-[820px] px-8 py-8 font-serif text-[12px] leading-relaxed sm:px-12" style={{ minHeight: 560 }}>
          {p === 0 && doc.before.length > 0 && (
            <div className="mb-5 whitespace-pre-wrap">
              {doc.before.map((l, i) => <div key={i} className={cx(i === 0 && 'mb-2 text-base font-bold tracking-wide uppercase')}>{l || '\u00a0'}</div>)}
            </div>
          )}
          {doc.header ? (
            <table className="w-full border-collapse font-sans text-[11px]">
              <thead>
                <tr className="border-y-2 border-slate-700">{doc.header.map((h, i) => <th key={i} className="px-1.5 py-1 text-left font-semibold">{h}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i} className="border-b border-slate-200 odd:bg-slate-50/70">
                    {r.map((c, j) => <td key={j} className={cx('px-1.5 py-[3px] align-top', /^[\d\s.,€x%-]+$/.test(c) && 'text-right tabular-nums')}>{c}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : p === 0 && doc.before.length === 0 && <pre className="font-mono whitespace-pre-wrap">{attachment.text}</pre>}
          {p === pages - 1 && doc.after.length > 0 && (
            <div className="mt-5 whitespace-pre-wrap">{doc.after.map((l, i) => <div key={i}>{l || '\u00a0'}</div>)}</div>
          )}
          <div className="mt-6 flex justify-between border-t border-slate-200 pt-2 font-sans text-[10px] text-slate-400">
            <span>{attachment.name}</span>
            <span>Page {p + 1} / {pages}</span>
          </div>
        </motion.div>
      ))}
    </div>
  )
}

export function Messages({ detail }: { detail: RequestDetail }) {
  const lang = useLang()
  const m = detail.message
  return (
    <div className="space-y-6">
      {m ? (
        <article className="rounded-2xl border border-line bg-surface-2/60">
          <header className="flex flex-wrap items-start gap-3 border-b border-line p-4">
            <span className="grid size-10 place-items-center rounded-full bg-accent-gradient text-sm font-semibold text-white">{(m.displayName || m.from).slice(0, 1).toUpperCase()}</span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold">{m.displayName} <span className="font-normal text-subtle">&lt;{m.from}&gt;</span></p>
              <p className="text-xs text-subtle">to {m.to} · {fmtDateTime(m.receivedAt, lang)} · thread <span className="font-mono">{m.threadId}</span></p>
              <p className="mt-1.5 text-base font-medium">{m.subject}</p>
            </div>
            {detail.requester.verified ? <Chip tone="success">Verified sender</Chip> : <Chip tone="danger">Unverified sender</Chip>}
          </header>
          <div className="p-4 text-sm whitespace-pre-wrap text-fg">{m.body}</div>
          {m.attachments.length > 0 && (
            <div className="flex flex-wrap gap-2 border-t border-line p-4">
              {m.attachments.map((a) => (
                <a key={a.name} href={`#att-${encodeURIComponent(a.name)}`} className="flex items-center gap-2 rounded-lg bg-elevated px-3 py-2 text-xs ring-1 ring-line hover:ring-line-strong">
                  <Paperclip className="size-3.5 text-accent" />
                  <span className="font-medium">{a.name}</span>
                  <span className="text-subtle">{(a.sizeBytes / 1024).toFixed(0)} KB{a.pages ? ` · ${a.pages} p.` : ''}</span>
                </a>
              ))}
            </div>
          )}
        </article>
      ) : <EmptyState icon={<Mail className="size-5" />} title="No message" />}

      {m?.attachments.map((a) => (
        <section key={a.name} id={`att-${encodeURIComponent(a.name)}`} className="rounded-2xl bg-slate-500/10 p-4 sm:p-6">
          <h4 className="mb-4 flex items-center gap-2 text-sm font-semibold"><FileText className="size-4 text-accent" />{a.name} <span className="text-xs font-normal text-subtle">{a.contentType}</span></h4>
          <PaperDocument attachment={a} />
        </section>
      ))}

      <section>
        <h4 className="mb-3 text-sm font-semibold">Thread</h4>
        {detail.thread.length === 0 ? <p className="text-xs text-subtle">No other message in this thread yet.</p> : (
          <ol className="space-y-3">
            {detail.thread.map((t) => {
              const out = t.direction === 'outbound'
              return (
                <motion.li key={t.messageId} initial={{ opacity: 0, x: out ? 16 : -16 }} animate={{ opacity: 1, x: 0 }} className={cx('flex', out ? 'justify-end' : 'justify-start')}>
                  <div className={cx('max-w-[80%] rounded-2xl p-3.5 ring-1', out ? 'rounded-br-md bg-indigo-500/10 ring-indigo-500/25' : 'rounded-bl-md bg-surface-2 ring-line')}>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-subtle">
                      {out ? <ArrowUpRight className="size-3.5 text-accent" /> : <ArrowDownLeft className="size-3.5 text-sky-500" />}
                      <span className="font-medium text-fg">{out ? t.to : t.from}</span>
                      <Chip tone={t.kind === 'reply' ? 'success' : t.kind === 'escalation' ? 'warning' : t.kind === 'clarification' ? 'waiting' : 'neutral'}>{humanize(t.kind)}</Chip>
                      <span className="uppercase">{t.language}</span>
                      <span>{fmtDateTime(t.at, lang)}</span>
                    </div>
                    <p className="mt-1 text-sm font-medium">{t.subject}</p>
                    <p className="mt-1 text-sm whitespace-pre-wrap text-muted">{t.body}</p>
                  </div>
                </motion.li>
              )
            })}
          </ol>
        )}
      </section>
    </div>
  )
}
