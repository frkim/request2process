import { Factory, Handshake, ShieldCheck, ShieldX, Truck } from 'lucide-react'
import { motion } from 'motion/react'
import type { Decision, PartnerExchange, RequestDetail } from '../../api/types'
import { Chip, EmptyState, StateChip } from '../../components/ui'
import { JsonView } from '../../components/JsonView'
import { cx, fmtDateTime, humanize } from '../../utils/format'
import { fadeUp, staggerContainer } from '../../utils/motion'
import { useLang } from '../../i18n'
import { Link } from 'react-router-dom'

export function Partners({ exchanges }: { exchanges: PartnerExchange[] }) {
  const lang = useLang()
  if (exchanges.length === 0) return <EmptyState icon={<Handshake className="size-5" />} title="No partner exchange" detail="Supplier and carrier agents are contacted over A2A (or MCP fallback) when sourcing needs them." />
  return (
    <motion.ol variants={staggerContainer} initial="hidden" animate="show" className="space-y-4">
      {exchanges.map((x, i) => (
        <motion.li key={i} variants={fadeUp} className="rounded-2xl border border-line bg-surface-2/60 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className={cx('grid size-8 place-items-center rounded-lg', x.partner === 'supplier' ? 'bg-amber-500/12 text-amber-600' : 'bg-sky-500/12 text-sky-600')}>
              {x.partner === 'supplier' ? <Factory className="size-4" /> : <Truck className="size-4" />}
            </span>
            <span className="text-sm font-semibold">{x.partner === 'supplier' ? 'Supplier agent · Voltis Industrie' : 'Carrier agent · TransAlp Logistique'}</span>
            <Chip tone="neutral" className="font-mono">{x.capability}</Chip>
            <Chip tone={x.route === 'a2a' ? 'waiting' : 'accent'} className="uppercase">{x.route === 'a2a' ? 'A2A JSON-RPC' : 'MCP fallback'}</Chip>
            {x.withinPolicy ? <Chip tone="success"><ShieldCheck className="size-3" />Within policy</Chip> : <Chip tone="danger"><ShieldX className="size-3" />Outside policy</Chip>}
            <span className="ml-auto text-[11px] text-subtle">{fmtDateTime(x.at, lang)}</span>
          </div>
          {x.acceptedTerms && <p className="mt-2 text-xs text-muted">Accepted terms: <span className="font-medium text-fg">{x.acceptedTerms}</span></p>}
          <div className="mt-3 grid gap-3 lg:grid-cols-2">
            <div><p className="mb-1 text-[11px] font-semibold text-subtle uppercase">Request →</p><JsonView value={x.request} className="max-h-72" /></div>
            <div><p className="mb-1 text-[11px] font-semibold text-subtle uppercase">← Response</p><JsonView value={x.response} className="max-h-72" /></div>
          </div>
        </motion.li>
      ))}
    </motion.ol>
  )
}

const DECISION_TONE: Record<Decision['action'], 'success' | 'accent' | 'danger' | 'warning' | 'neutral' | 'info'> = {
  'auto-approve': 'success', approve: 'success', edit: 'accent', reject: 'danger', escalate: 'warning', retry: 'warning',
  cancel: 'neutral', reassign: 'info', comment: 'neutral', replay: 'warning',
}

export function AuditTab({ detail }: { detail: RequestDetail }) {
  const lang = useLang()
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <section>
        <h4 className="mb-3 flex items-center justify-between text-sm font-semibold">Decisions
          <Link to={`/audit?requestId=${detail.requestId}`} className="text-xs font-normal text-accent hover:underline">Full audit trail →</Link>
        </h4>
        {detail.decisions.length === 0 ? <p className="text-xs text-subtle">No decision recorded yet.</p> : (
          <ul className="space-y-2">
            {detail.decisions.map((d) => (
              <li key={d.decisionId} className="rounded-xl border border-line p-3">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <Chip tone={DECISION_TONE[d.action]}>{humanize(d.action)}</Chip>
                  <Chip tone={d.actorType === 'human' ? 'accent' : d.actorType === 'agent' ? 'info' : 'neutral'}>{d.actorType}</Chip>
                  <span className="font-mono text-muted">{d.actorId}</span>
                  <span className="ml-auto text-subtle">{fmtDateTime(d.at, lang)}</span>
                </div>
                <p className="mt-1.5 text-sm">{d.reason}</p>
                {d.edits && <p className="mt-1 text-xs text-accent">Edits: {d.edits}</p>}
              </li>
            ))}
          </ul>
        )}
        {detail.comments.length > 0 && (
          <>
            <h4 className="mt-6 mb-3 text-sm font-semibold">Comments</h4>
            <ul className="space-y-2">
              {detail.comments.map((c, i) => (
                <li key={i} className="rounded-xl bg-surface-2 p-3 text-sm ring-1 ring-line">
                  <div className="mb-1 text-[11px] text-subtle"><span className="font-medium text-fg">{c.user}</span> · {fmtDateTime(c.at, lang)}</div>
                  {c.text}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      <section>
        <h4 className="mb-3 text-sm font-semibold">State transitions</h4>
        <ol className="relative space-y-3 border-l border-line-strong pl-5">
          {detail.transitions.map((tr, i) => (
            <li key={i} className="relative">
              <span className="absolute top-1.5 -left-[25px] size-2.5 rounded-full bg-accent-gradient ring-4 ring-[var(--bg)]" />
              <div className="flex flex-wrap items-center gap-1.5">
                {tr.from && <><StateChip state={tr.from} /><span className="text-subtle">→</span></>}
                <StateChip state={tr.to} />
                <span className="ml-auto text-[11px] text-subtle tabular">{fmtDateTime(tr.at, lang)}</span>
              </div>
              <p className="mt-0.5 text-xs text-muted"><span className="font-mono">{tr.actorId}</span> — {tr.reason}</p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
