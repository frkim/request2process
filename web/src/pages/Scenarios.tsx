import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'motion/react'
import { FlaskConical, Mail, Play, Presentation, RotateCcw, Send, Target } from 'lucide-react'
import { endpoints } from '../api/endpoints'
import { errorMessage } from '../api/client'
import { loadSnapshot } from '../api/stream'
import { queryClient } from '../api/queryClient'
import type { Channel, IntakeTestResult, Scenario } from '../api/types'
import { toast, useLive } from '../store/live'
import { useT } from '../i18n'
import { Button, Chip, EmptyState, ErrorState, Field, PageHeader, Panel, Skeleton } from '../components/ui'
import { Dialog } from '../components/overlay'
import { fadeUp, staggerContainer } from '../utils/motion'
import { cx } from '../utils/format'

const PRIORITY_TONE = { MVP: 'success', V1: 'info', V2: 'waiting' } as const

function ScenarioCard({ s, profiles, activeProfile }: { s: Scenario; profiles: { id: string; label: string }[]; activeProfile: string | undefined }) {
  const t = useT()
  const navigate = useNavigate()
  const [variant, setVariant] = useState('')
  const [profile, setProfile] = useState('')
  const [busy, setBusy] = useState(false)
  const run = async () => {
    setBusy(true)
    try {
      const r = await endpoints.runScenario(s.id, { ...(variant ? { variant } : {}), ...(profile ? { profile } : {}) })
      toast({ level: 'success', title: `${s.id} started`, detail: s.title, requestId: r.requestId })
      navigate(`/requests/${r.requestId}`)
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    } finally {
      setBusy(false)
    }
  }
  return (
    <motion.article variants={fadeUp} className="panel group relative flex flex-col overflow-hidden p-4">
      <div className="pointer-events-none absolute -top-16 -right-16 size-40 rounded-full bg-gradient-to-br from-indigo-500/20 to-cyan-400/10 blur-2xl transition-transform duration-500 group-hover:scale-125" />
      <div className="relative flex items-start gap-3">
        <div className="grid size-11 shrink-0 place-items-center rounded-xl bg-accent-gradient text-sm font-bold text-white shadow-md shadow-indigo-500/25">{s.id}</div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <h3 className="text-sm font-semibold">{s.title}</h3>
            <Chip tone={PRIORITY_TONE[s.priority]}>{s.priority}</Chip>
            <Chip tone="neutral">{s.useCase}</Chip>
          </div>
          <p className="mt-1 text-xs text-muted">{s.description}</p>
        </div>
      </div>
      <p className="relative mt-3 flex gap-1.5 rounded-lg bg-surface-2 p-2.5 text-xs ring-1 ring-line"><Target className="mt-0.5 size-3.5 shrink-0 text-accent" /><span><span className="font-medium">Expected:</span> {s.expected}</span></p>
      <div className="relative mt-auto flex flex-wrap items-end gap-2 pt-3">
        {s.variants.length > 0 && (
          <select className="input w-auto text-xs" value={variant} onChange={(e) => setVariant(e.target.value)} aria-label="Variant">
            <option value="">Default variant</option>
            {s.variants.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        )}
        <select className="input w-auto max-w-[180px] text-xs" value={profile} onChange={(e) => setProfile(e.target.value)} aria-label="Profile">
          <option value="">Profile: {activeProfile ?? 'active'}</option>
          {profiles.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
        </select>
        <Button variant="primary" size="sm" className="ml-auto" loading={busy} icon={<Play className="size-3.5" />} onClick={() => void run()}>{t('scenarios.run')}</Button>
      </div>
      {s.lastRequestId && <Link to={`/requests/${s.lastRequestId}`} className="relative mt-2 font-mono text-[11px] text-accent hover:underline">Last run: {s.lastRequestId} →</Link>}
    </motion.article>
  )
}

const GUIDE = [
  { at: '0:00', title: 'Set the scene', text: 'Overview: live process flow, KPI tiles, empty approvals. Explain the simulated estate (ERP, CRM, WMS via MCP; supplier and carrier via A2A).', link: '/' },
  { at: '1:00', title: 'S3 — 38-line PDF order', text: 'Run S3. Watch intake qualify it and extraction structure 38 lines; open the Message tab to show the PDF.', scenario: 'S3' },
  { at: '3:00', title: 'Findings and sourcing', text: 'Findings: price variances, obsolete reference, 1,000 × VLT-DJ16-1P short at LYS. Partner exchanges: supplier quote and carrier options over A2A.', link: '/requests' },
  { at: '4:30', title: 'Approve with a natural-language edit', text: 'Teams card preview, then Edit: “Prefer a single delivery even if it arrives a day later”. Show the v2 diff, then Approve.', link: '/approvals' },
  { at: '6:00', title: 'Execution in the systems of record', text: 'Systems: the transfer in WMS, the order in ERP and the carrier booking glow as “created by agent”. Confirmation email in the Mailbox.', link: '/systems' },
  { at: '7:00', title: 'S8 — “Where is my order 4471?”', text: 'Run S8: autonomous grounded answer in under a minute, no write.', scenario: 'S8' },
  { at: '8:00', title: 'Ask the business assistant', text: '“Which orders over €100k are blocked and why?” — answers cite request chips.', link: '/assistant' },
  { at: '9:00', title: 'Polymorphism', text: 'Settings → Customer profile: switch to strict-hitl (or occasional-customer) and replay S1: the same agents now ask for approval and change tone.', scenario: 'S1' },
  { at: '10:30', title: 'Resilience (optional)', text: 'Inject an ERP failure and run S6: retries, Failed → Escalated, then clear the failure and Retry.', scenario: 'S6' },
  { at: '11:30', title: 'Wrap up', text: 'Request timeline, line statuses, KPIs and the hash-chained audit trail; then Agent 365 for inventory and governance.', link: '/audit' },
]

function ComposeForm() {
  const t = useT()
  const [channel, setChannel] = useState<Channel>('email')
  const [from, setFrom] = useState('commandes@elec-martin.example')
  const [displayName, setDisplayName] = useState('Électricité Martin SARL')
  const [subject, setSubject] = useState('Commande chantier Lyon 7e')
  const [body, setBody] = useState('Bonjour,\n\nMerci de nous livrer :\n- 40 × KBL-ICTA-20-100 gaine ICTA 20 mm\n- 24 × AMP-DJ16-1P disjoncteur 16A\n\nLivraison à Lyon sous 48 h.\n\nCordialement,\nJ. Martin')
  const [attName, setAttName] = useState('')
  const [attText, setAttText] = useState('')
  const [threadId, setThreadId] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<IntakeTestResult | null>(null)
  const submit = async () => {
    setBusy(true)
    setResult(null)
    try {
      const r = await endpoints.intakeTest({
        channel, from, displayName, subject, body,
        attachments: attName && attText ? [{ name: attName, contentType: attName.endsWith('.pdf') ? 'application/pdf' : 'text/plain', text: attText }] : [],
        ...(threadId ? { threadId } : {}),
      })
      setResult(r)
      toast({ level: r.duplicate ? 'warning' : 'success', title: r.duplicate ? 'Duplicate detected' : 'Test message received', detail: r.linkedTo ? `Linked to ${r.linkedTo}` : r.requestId, requestId: r.requestId })
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); void submit() }}>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Channel">
          <select className="input" value={channel} onChange={(e) => setChannel(e.target.value as Channel)}>
            {(['email', 'teams', 'portal', 'api', 'a2a'] as Channel[]).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="From"><input className="input" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="Display name"><input className="input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} /></Field>
      </div>
      <Field label="Subject"><input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} /></Field>
      <Field label="Body"><textarea className="input min-h-32 font-mono text-xs" value={body} onChange={(e) => setBody(e.target.value)} /></Field>
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Attachment name (optional)"><input className="input" value={attName} onChange={(e) => setAttName(e.target.value)} placeholder="commande.pdf" /></Field>
        <div className="sm:col-span-2"><Field label="Attachment text"><input className="input" value={attText} onChange={(e) => setAttText(e.target.value)} placeholder="Ref | Description | Qty" /></Field></div>
      </div>
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-56"><Field label="Thread id (optional)"><input className="input font-mono" value={threadId} onChange={(e) => setThreadId(e.target.value)} /></Field></div>
        <Button type="submit" variant="primary" loading={busy} icon={<Send className="size-4" />} disabled={!from || !subject}>Send</Button>
        {result && (
          <span className="flex items-center gap-2 text-xs">
            <Link to={`/requests/${result.requestId}`} className="font-mono text-accent hover:underline">{result.requestId} →</Link>
            {result.duplicate && <Chip tone="warning">duplicate</Chip>}
            {result.linkedTo && <Chip tone="info">linked to {result.linkedTo}</Chip>}
          </span>
        )}
      </div>
      <p className="text-[11px] text-subtle">{t('scenarios.compose')}: the message goes through the same intake, safety checks and agents as real traffic.</p>
    </form>
  )
}

export default function Scenarios() {
  const t = useT()
  const navigate = useNavigate()
  const settings = useLive((s) => s.settings)
  const q = useQuery({ queryKey: ['scenarios'], queryFn: endpoints.scenarios })
  const config = useQuery({ queryKey: ['config'], queryFn: endpoints.config })
  const [resetOpen, setResetOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const profiles = (config.data?.profiles ?? []).map((p) => ({ id: p.id, label: p.label }))

  const reset = async () => {
    setBusy(true)
    try {
      const r = await endpoints.reset()
      toast({ level: 'success', title: 'Demo reset', detail: `Completed in ${r.durationMs} ms` })
      useLive.setState({ requests: {}, activity: [], alerts: [], kpiHistory: [] })
      await loadSnapshot()
      await queryClient.invalidateQueries()
      setResetOpen(false)
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    } finally {
      setBusy(false)
    }
  }
  const runQuick = async (id: string) => {
    try {
      const r = await endpoints.runScenario(id, {})
      navigate(`/requests/${r.requestId}`)
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    }
  }

  return (
    <div>
      <PageHeader title={t('scenarios.title')} subtitle={t('scenarios.subtitle')} icon={<FlaskConical className="size-5" />}
        actions={<>
          {settings && <Chip tone="accent" className="h-7 px-3">Profile: {settings.activeProfile}</Chip>}
          <Button variant="danger" icon={<RotateCcw className="size-4" />} onClick={() => setResetOpen(true)}>{t('scenarios.reset')}</Button>
        </>} />

      <div className="grid gap-4 2xl:grid-cols-[1fr_400px]">
        <div>
          {q.isLoading ? (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-56 rounded-2xl" />)}</div>
          ) : q.isError ? <div className="panel"><ErrorState error={q.error} onRetry={() => void q.refetch()} /></div> : (q.data?.items.length ?? 0) === 0 ? <div className="panel"><EmptyState title={t('common.empty')} /></div> : (
            <motion.div variants={staggerContainer} initial="hidden" animate="show" className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {q.data!.items.map((s) => <ScenarioCard key={s.id} s={s} profiles={profiles} activeProfile={settings?.activeProfile} />)}
            </motion.div>
          )}
          <Panel className="mt-4" title={t('scenarios.compose')} icon={<Mail className="size-4" />}><ComposeForm /></Panel>
        </div>

        <Panel title={t('scenarios.guide')} icon={<Presentation className="size-4" />} className="h-fit 2xl:sticky 2xl:top-20">
          <ol className="relative space-y-4 border-l border-line-strong pl-5">
            {GUIDE.map((g, i) => (
              <motion.li key={g.at} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0, transition: { delay: 0.04 * i } }} className="relative">
                <span className={cx('absolute top-0.5 -left-[29px] grid size-4 place-items-center rounded-full text-[8px] font-bold text-white ring-4 ring-[var(--elevated)]', 'bg-accent-gradient')}>{i + 1}</span>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] text-accent tabular">{g.at}</span>
                  <span className="text-sm font-semibold">{g.title}</span>
                </div>
                <p className="mt-0.5 text-xs text-muted">{g.text}</p>
                <div className="mt-1.5">
                  {g.scenario ? <Button size="sm" icon={<Play className="size-3" />} onClick={() => void runQuick(g.scenario!)}>Run {g.scenario}</Button>
                    : g.link ? <Link to={g.link} className="text-xs text-accent hover:underline">Open →</Link> : null}
                </div>
              </motion.li>
            ))}
          </ol>
        </Panel>
      </div>

      <Dialog open={resetOpen} onClose={() => setResetOpen(false)} title={t('scenarios.reset')} description={t('settings.resetConfirm')} size="sm" icon={<RotateCcw className="size-4" />}
        footer={<><Button onClick={() => setResetOpen(false)}>{t('common.cancel')}</Button><Button variant="danger" loading={busy} onClick={() => void reset()}>{t('common.confirm')}</Button></>} />
    </div>
  )
}
