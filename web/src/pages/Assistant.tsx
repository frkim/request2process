import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { Bot, CornerDownLeft, MessagesSquare, ShieldCheck, ShieldQuestion, Sparkles, UserRound } from 'lucide-react'
import { endpoints } from '../api/endpoints'
import { errorMessage } from '../api/client'
import type { AssistantAnswer } from '../api/types'
import { useT, useLang } from '../i18n'
import { Button, Chip, PageHeader } from '../components/ui'
import { renderMarkdown } from '../utils/markdown'
import { cx } from '../utils/format'

interface Msg { id: number; role: 'user' | 'assistant' | 'error'; text: string; answer?: AssistantAnswer }

const SUGGESTIONS = {
  en: ['Which orders over €100k are blocked and why?', 'Why is the Installelec order waiting?', 'Where is order 4471?', 'What needs my approval today?'],
  fr: ['Quelles commandes de plus de 100 k€ sont bloquées et pourquoi ?', 'Pourquoi la commande Installelec est-elle en attente ?', 'Où en est la commande 4471 ?', 'Qu’est-ce qui attend ma validation aujourd’hui ?'],
}

export default function Assistant() {
  const t = useT()
  const lang = useLang()
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const nextId = useRef(1)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [msgs, busy])

  const ask = async (question: string) => {
    const q = question.trim()
    if (!q || busy) return
    setInput('')
    setMsgs((m) => [...m, { id: nextId.current++, role: 'user', text: q }])
    setBusy(true)
    try {
      const a = await endpoints.ask(q, lang)
      setMsgs((m) => [...m, { id: nextId.current++, role: 'assistant', text: a.answer, answer: a }])
    } catch (e) {
      const em = errorMessage(e)
      setMsgs((m) => [...m, { id: nextId.current++, role: 'error', text: `${em.title}${em.detail ? ` — ${em.detail}` : ''}` }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeader title={t('assistant.title')} subtitle={t('assistant.subtitle')} icon={<MessagesSquare className="size-5" />} />
      <div className="panel mx-auto flex h-[calc(100vh-210px)] max-w-4xl flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
          {msgs.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-5 text-center">
              <motion.div initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="logo-mark grid size-14 place-items-center rounded-2xl text-white shadow-xl shadow-indigo-500/30"><Sparkles className="size-7" /></motion.div>
              <div>
                <p className="text-lg font-semibold">{t('assistant.title')}</p>
                <p className="text-sm text-muted">{t('assistant.subtitle')}</p>
              </div>
              <div className="grid w-full max-w-2xl gap-2 sm:grid-cols-2">
                {SUGGESTIONS[lang].map((s, i) => (
                  <motion.button key={s} type="button" onClick={() => void ask(s)} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0, transition: { delay: 0.05 * i } }}
                    className="rounded-xl bg-surface-2 p-3 text-left text-sm ring-1 ring-line transition-all hover:-translate-y-0.5 hover:ring-indigo-500/40">
                    {s}
                  </motion.button>
                ))}
              </div>
            </div>
          )}
          <AnimatePresence initial={false}>
            {msgs.map((m) => (
              <motion.div key={m.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className={cx('flex gap-3', m.role === 'user' && 'flex-row-reverse')}>
                <span className={cx('grid size-8 shrink-0 place-items-center rounded-full', m.role === 'user' ? 'bg-surface-2 ring-1 ring-line' : 'bg-accent-gradient text-white')}>
                  {m.role === 'user' ? <UserRound className="size-4" /> : <Bot className="size-4" />}
                </span>
                <div className={cx('max-w-[80%] rounded-2xl px-4 py-3 text-sm', m.role === 'user' ? 'rounded-tr-md bg-indigo-500/12 ring-1 ring-indigo-500/25' : m.role === 'error' ? 'rounded-tl-md bg-rose-500/10 text-rose-700 ring-1 ring-rose-500/25 dark:text-rose-300' : 'rounded-tl-md bg-surface-2 ring-1 ring-line')}>
                  {m.role === 'assistant' ? <div className="markdown" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.text) }} /> : <p className="whitespace-pre-wrap">{m.text}</p>}
                  {m.answer && (
                    <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-line pt-2.5">
                      {m.answer.references.map((r) => (
                        <Link key={r.requestId} to={`/requests/${r.requestId}`} className="inline-flex items-center gap-1 rounded-full bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-accent ring-1 ring-indigo-500/25 hover:bg-indigo-500/20">
                          <span className="font-mono">{r.requestId}</span>{r.label && <span className="text-muted">· {r.label}</span>}
                        </Link>
                      ))}
                      <span className="ml-auto flex items-center gap-1.5">
                        {m.answer.grounded ? <Chip tone="success"><ShieldCheck className="size-3" />{t('assistant.grounded')}</Chip> : <Chip tone="warning"><ShieldQuestion className="size-3" />{t('assistant.notGrounded')}</Chip>}
                        <Chip tone="neutral" className="font-mono">{m.answer.model ?? 'deterministic'}</Chip>
                      </span>
                    </div>
                  )}
                </div>
              </motion.div>
            ))}
          </AnimatePresence>
          {busy && (
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex gap-3">
              <span className="grid size-8 place-items-center rounded-full bg-accent-gradient text-white"><Bot className="size-4" /></span>
              <div className="flex items-center gap-1 rounded-2xl rounded-tl-md bg-surface-2 px-4 py-3 ring-1 ring-line" aria-label="Assistant is typing">
                {[0, 1, 2].map((i) => <span key={i} className="typing-dot size-2 rounded-full bg-indigo-400" style={{ animationDelay: `${i * 0.15}s` }} />)}
              </div>
            </motion.div>
          )}
          <div ref={endRef} />
        </div>
        <form className="flex items-end gap-2 border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); void ask(input) }}>
          <textarea
            className="input max-h-40 min-h-[44px] flex-1 resize-none"
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void ask(input) } }}
            placeholder={t('assistant.placeholder')}
            aria-label={t('assistant.placeholder')}
          />
          <Button type="submit" variant="primary" loading={busy} disabled={!input.trim()} icon={<CornerDownLeft className="size-4" />}>{t('assistant.send')}</Button>
        </form>
        {msgs.length > 0 && (
          <div className="flex gap-1.5 overflow-x-auto border-t border-line px-3 py-2">
            {SUGGESTIONS[lang].map((s) => <button key={s} type="button" disabled={busy} onClick={() => void ask(s)} className="shrink-0 rounded-full px-2.5 py-1 text-[11px] text-muted ring-1 ring-line hover:text-fg disabled:opacity-50">{s}</button>)}
          </div>
        )}
      </div>
    </div>
  )
}
