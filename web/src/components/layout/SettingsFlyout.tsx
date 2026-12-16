import { useRef, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Check, Monitor, Moon, PauseCircle, PlayCircle, RotateCcw, Settings2, Sun } from 'lucide-react'
import { Flyout, Dialog } from '../overlay'
import { Button, Chip, Field, Segmented, Slider, Toggle } from '../ui'
import { useUi, type ThemeMode } from '../../store/ui'
import { useLive, toast } from '../../store/live'
import { useT } from '../../i18n'
import { endpoints } from '../../api/endpoints'
import { errorMessage } from '../../api/client'
import { loadSnapshot } from '../../api/stream'
import { queryClient } from '../../api/queryClient'
import type { RequestType, Role, Settings } from '../../api/types'
import { cx, fmtMoney } from '../../utils/format'

const ROLES: { id: Role; desc: string }[] = [
  { id: 'viewer', desc: 'Read only, sensitive fields masked' },
  { id: 'operator', desc: 'Retry, reassign, comment, cancel before execution' },
  { id: 'approver', desc: 'Approve, edit, reject — same decision as in Teams' },
  { id: 'owner', desc: 'Workstream owner: pause or resume autonomy, comment' },
  { id: 'admin', desc: 'Everything, including replay of dead-lettered requests' },
  { id: 'auditor', desc: 'Full audit trail, read and export' },
]

const REQUEST_TYPES: RequestType[] = ['sales-order', 'order-change', 'order-status-query', 'claim', 'supplier-confirmation', 'service-request']
const FAILURES: (keyof Settings['failures'])[] = ['erp', 'wms', 'crm', 'supplier', 'carrier']

function Section({ title, children, hint }: { title: string; children: ReactNode; hint?: ReactNode }) {
  return (
    <section className="border-b border-line px-5 py-4">
      <h3 className="mb-2 text-[11px] font-semibold tracking-[0.14em] text-subtle uppercase">{title}</h3>
      {hint}
      <div className="space-y-1">{children}</div>
    </section>
  )
}

async function updateSettings(patch: Partial<Settings>) {
  const live = useLive.getState()
  const prev = live.settings
  if (prev) live.setSettings({ ...prev, ...patch, failures: { ...prev.failures, ...(patch.failures ?? {}) } })
  try {
    const next = await endpoints.putSettings(patch)
    useLive.getState().setSettings(next)
  } catch (e) {
    if (prev) useLive.getState().setSettings(prev)
    const m = errorMessage(e)
    toast({ level: 'error', title: m.title, detail: m.detail })
  }
}

function CommittedSlider({ value, commit, ...rest }: { value: number; commit: (v: number) => void; min: number; max: number; step: number; label: ReactNode; format: (v: number) => string; disabled?: boolean }) {
  const [draft, setDraft] = useState<number | null>(null)
  const timer = useRef<number | undefined>(undefined)
  return (
    <Slider
      {...rest}
      value={draft ?? value}
      onChange={(v) => {
        setDraft(v)
        window.clearTimeout(timer.current)
        timer.current = window.setTimeout(() => {
          commit(v)
          setDraft(null)
        }, 400)
      }}
    />
  )
}

export function SettingsFlyout() {
  const t = useT()
  const ui = useUi()
  const settings = useLive((s) => s.settings)
  const config = useQuery({ queryKey: ['config'], queryFn: endpoints.config, enabled: ui.settingsOpen })
  const [autonomyPrompt, setAutonomyPrompt] = useState<{ type: RequestType; paused: boolean } | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [resetOpen, setResetOpen] = useState(false)

  const submitAutonomy = async () => {
    if (!autonomyPrompt || !reason.trim()) return
    setBusy(true)
    try {
      const s = await endpoints.autonomy(autonomyPrompt.type, autonomyPrompt.paused, reason.trim())
      useLive.getState().setSettings(s)
      toast({ level: 'success', title: `Autonomy ${autonomyPrompt.paused ? 'paused' : 'resumed'}`, detail: autonomyPrompt.type })
      setAutonomyPrompt(null)
      setReason('')
    } catch (e) {
      const m = errorMessage(e)
      toast({ level: 'error', title: m.title, detail: m.detail })
    } finally {
      setBusy(false)
    }
  }

  const doReset = async () => {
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

  const themeOptions: { value: ThemeMode; label: string; icon: ReactNode }[] = [
    { value: 'light', label: t('theme.light'), icon: <Sun className="size-3.5" /> },
    { value: 'dark', label: t('theme.dark'), icon: <Moon className="size-3.5" /> },
    { value: 'system', label: t('theme.system'), icon: <Monitor className="size-3.5" /> },
  ]

  const disabled = !settings

  return (
    <>
      <Flyout open={ui.settingsOpen} onClose={() => ui.setSettingsOpen(false)} title={t('settings.title')} icon={<Settings2 className="size-4" />} width={460}>
        <Section title={t('settings.appearance')}>
          <div className="flex flex-wrap items-center justify-between gap-2 py-1.5">
            <span className="text-sm">{t('top.theme')}</span>
            <Segmented label={t('top.theme')} options={themeOptions} value={ui.theme} onChange={ui.setTheme} size="sm" />
          </div>
          <div className="flex items-center justify-between gap-2 py-1.5">
            <span className="text-sm">{t('settings.language')}</span>
            <Segmented label={t('settings.language')} options={[{ value: 'en', label: 'English' }, { value: 'fr', label: 'Français' }]} value={ui.lang} onChange={ui.setLang} size="sm" />
          </div>
          <div className="flex items-center justify-between gap-2 py-1.5">
            <span className="text-sm">{t('settings.density')}</span>
            <Segmented label={t('settings.density')} options={[{ value: 'compact', label: t('settings.compact') }, { value: 'comfortable', label: t('settings.comfortable') }]} value={ui.density} onChange={ui.setDensity} size="sm" />
          </div>
          <Toggle label={t('settings.reduceMotion')} checked={ui.reduceMotion} onChange={ui.setReduceMotion} />
        </Section>

        <Section title={t('settings.identity')}>
          <Field label={t('settings.user')}>
            <input className="input" value={ui.user} onChange={(e) => ui.setUser(e.target.value)} />
          </Field>
          <div className="pt-2" role="radiogroup" aria-label={t('settings.role')}>
            <span className="mb-1 block text-xs font-medium text-muted">{t('settings.role')}</span>
            <div className="grid grid-cols-2 gap-1.5">
              {ROLES.map((r) => (
                <button key={r.id} type="button" role="radio" aria-checked={ui.role === r.id} onClick={() => ui.setRole(r.id)}
                  className={cx('rounded-xl p-2.5 text-left ring-1 transition-all', ui.role === r.id ? 'bg-indigo-500/10 ring-indigo-500/40' : 'ring-line hover:ring-line-strong')}>
                  <span className="flex items-center justify-between text-sm font-medium capitalize">{r.id}{ui.role === r.id && <Check className="size-3.5 text-accent" />}</span>
                  <span className="mt-0.5 block text-[11px] leading-snug text-subtle">{r.desc}</span>
                </button>
              ))}
            </div>
          </div>
        </Section>

        <Section title={t('settings.demo')} hint={disabled && <p className="mb-2 text-xs text-amber-600 dark:text-amber-300">{t('settings.serverUnavailable')}</p>}>
          <CommittedSlider label={t('settings.speed')} min={0.25} max={4} step={0.25} value={settings?.demoSpeed ?? 1} format={(v) => `${v.toFixed(2)}×`} commit={(v) => void updateSettings({ demoSpeed: v })} disabled={disabled} />
          <Toggle label={t('settings.liveTraffic')} checked={settings?.liveTraffic ?? false} onChange={(v) => void updateSettings({ liveTraffic: v })} disabled={disabled} />
          <CommittedSlider label={t('settings.interval')} min={5} max={120} step={5} value={settings?.liveTrafficIntervalSec ?? 30} format={(v) => `${v}s`} commit={(v) => void updateSettings({ liveTrafficIntervalSec: v })} disabled={disabled || !settings?.liveTraffic} />
          <Toggle label={t('settings.a2a')} hint={t('settings.a2aHint')} checked={settings?.a2aEnabled ?? true} onChange={(v) => void updateSettings({ a2aEnabled: v })} disabled={disabled} />
          <Toggle label={t('settings.llm')} hint={t('settings.llmHint')} checked={settings?.llmEnabled ?? true} onChange={(v) => void updateSettings({ llmEnabled: v })} disabled={disabled} />
          <CommittedSlider label={t('settings.latency')} min={0} max={3000} step={100} value={settings?.estateLatencyMs ?? 0} format={(v) => `${v} ms`} commit={(v) => void updateSettings({ estateLatencyMs: v })} disabled={disabled} />
          <div className="pt-2">
            <span className="mb-1.5 block text-xs font-medium text-muted">{t('settings.failures')}</span>
            <div className="flex flex-wrap gap-1.5">
              {FAILURES.map((f) => {
                const on = settings?.failures?.[f] ?? false
                return (
                  <button key={f} type="button" aria-pressed={on} disabled={disabled}
                    onClick={() => settings && void updateSettings({ failures: { ...settings.failures, [f]: !on } })}
                    className={cx('flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold uppercase ring-1 transition-all disabled:opacity-50',
                      on ? 'bg-rose-500/15 text-rose-600 ring-rose-500/40 dark:text-rose-300' : 'text-subtle ring-line hover:ring-line-strong')}>
                    <span className={cx('size-1.5 rounded-full', on ? 'bg-rose-500' : 'bg-emerald-500')} />
                    {f}
                  </button>
                )
              })}
            </div>
          </div>
        </Section>

        <Section title={t('settings.profile')}>
          <div className="space-y-1.5" role="radiogroup" aria-label={t('settings.profile')}>
            {(config.data?.profiles ?? []).map((p) => {
              const active = (settings?.activeProfile ?? config.data?.activeProfile) === p.id
              return (
                <button key={p.id} type="button" role="radio" aria-checked={active} disabled={disabled}
                  onClick={() => void updateSettings({ activeProfile: p.id })}
                  className={cx('w-full rounded-xl p-3 text-left ring-1 transition-all', active ? 'bg-indigo-500/10 ring-indigo-500/40 shadow-sm' : 'ring-line hover:ring-line-strong')}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium">{p.label}</span>
                    <span className="flex items-center gap-1.5">
                      <Chip tone="accent">{p.autonomyCeiling}</Chip>
                      {active && <Check className="size-4 text-accent" />}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-subtle">{p.description}</p>
                  <p className="mt-1.5 text-[11px] text-muted tabular">
                    Autonomous ≤ {fmtMoney(p.thresholds.autonomousMaxValue, ui.lang)} · simple ≤ {fmtMoney(p.thresholds.simpleApprovalMaxValue, ui.lang)} · variance {p.thresholds.maxPriceVariancePctSimple}% · tone {p.requesterTone}
                  </p>
                </button>
              )
            })}
            {config.isLoading && <div className="skeleton h-16" />}
            {config.isError && <p className="text-xs text-subtle">{errorMessage(config.error).title}</p>}
          </div>
        </Section>

        <Section title={t('settings.autonomy')}>
          {REQUEST_TYPES.map((rt) => {
            const paused = settings?.autonomyPaused?.[rt] ?? false
            return (
              <div key={rt} className="flex items-center justify-between gap-2 py-1">
                <span className="flex items-center gap-2 text-sm">
                  {paused ? <PauseCircle className="size-4 text-amber-500" /> : <PlayCircle className="size-4 text-emerald-500" />}
                  {t(`enum.${rt}`)}
                </span>
                <div className="flex items-center gap-2">
                  <Chip tone={paused ? 'warning' : 'success'}>{paused ? t('settings.paused') : t('settings.active')}</Chip>
                  <Button size="sm" disabled={disabled} onClick={() => { setReason(''); setAutonomyPrompt({ type: rt, paused: !paused }) }}>
                    {paused ? 'Resume' : 'Pause'}
                  </Button>
                </div>
              </div>
            )
          })}
        </Section>

        <div className="px-5 py-5">
          <Button variant="danger" className="w-full" icon={<RotateCcw className="size-4" />} onClick={() => setResetOpen(true)}>{t('settings.reset')}</Button>
        </div>
      </Flyout>

      <Dialog
        open={!!autonomyPrompt}
        onClose={() => setAutonomyPrompt(null)}
        title={autonomyPrompt ? `${autonomyPrompt.paused ? 'Pause' : 'Resume'} autonomy · ${t(`enum.${autonomyPrompt.type}`)}` : ''}
        description={t('common.reasonRequired')}
        size="sm"
        icon={autonomyPrompt?.paused ? <PauseCircle className="size-4" /> : <PlayCircle className="size-4" />}
        footer={<>
          <Button onClick={() => setAutonomyPrompt(null)}>{t('common.cancel')}</Button>
          <Button variant="primary" loading={busy} disabled={!reason.trim()} onClick={() => void submitAutonomy()}>{t('common.confirm')}</Button>
        </>}
      >
        <Field label={t('common.reason')}>
          <textarea data-autofocus className="input min-h-24" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Pricing incident under investigation" />
        </Field>
      </Dialog>

      <Dialog
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        title={t('settings.reset')}
        description={t('settings.resetConfirm')}
        size="sm"
        icon={<RotateCcw className="size-4" />}
        footer={<>
          <Button onClick={() => setResetOpen(false)}>{t('common.cancel')}</Button>
          <Button variant="danger" loading={busy} onClick={() => void doReset()} data-autofocus>{t('common.confirm')}</Button>
        </>}
      />
    </>
  )
}
