import { useState } from 'react'
import { COMMAND_ICON, COMMAND_VARIANT } from './commandMeta'
import type { Command, RequestDetail } from '../api/types'
import { endpoints } from '../api/endpoints'
import { ApiError, errorMessage } from '../api/client'
import { toast, useLive } from '../store/live'
import { useT } from '../i18n'
import { Dialog } from './overlay'
import { Button, Field } from './ui'
import { cx } from '../utils/format'

const EDIT_SUGGESTIONS = [
  'Prefer a single delivery even if it arrives a day later',
  'Use the equivalent substitute',
  'Split the delivery to ship available lines today',
  'Apply the contract price on every line',
]

export function CommandDialog({ requestId, command, onClose, onDone }: {
  requestId: string; command: Command | null; onClose: () => void; onDone?: (d: RequestDetail) => void
}) {
  const t = useT()
  const [reason, setReason] = useState('')
  const [instruction, setInstruction] = useState('')
  const [assignee, setAssignee] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const close = () => {
    setReason('')
    setInstruction('')
    setAssignee('')
    setError(null)
    onClose()
  }

  const invalid = !reason.trim() || (command === 'edit' && !instruction.trim()) || (command === 'reassign' && !assignee.trim())

  const submit = async () => {
    if (!command || invalid) return
    setBusy(true)
    setError(null)
    try {
      const d = await endpoints.command(requestId, {
        command,
        reason: reason.trim(),
        ...(command === 'edit' ? { instruction: instruction.trim() } : {}),
        ...(command === 'reassign' ? { assignee: assignee.trim() } : {}),
      })
      if (d && typeof d === 'object' && 'requestId' in d) {
        useLive.getState().upsertRequest(d, true)
        onDone?.(d)
      }
      toast({ level: 'success', title: `${t(`action.${command}`)} · ${requestId}`, detail: reason.trim(), requestId })
      close()
    } catch (e) {
      const m = errorMessage(e)
      const hint = e instanceof ApiError
        ? e.status === 403 ? 'Your role does not allow this action.' : e.status === 409 ? 'The request state does not allow this action any more.' : e.status === 422 ? 'The request was rejected as invalid.' : ''
        : ''
      setError(`${m.title}${m.detail ? ` — ${m.detail}` : ''}${hint ? ` ${hint}` : ''}`)
      toast({ level: 'error', title: m.title, detail: m.detail || hint, requestId })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open={!!command}
      onClose={close}
      title={command ? `${t(`action.${command}`)} · ${requestId}` : ''}
      description={t('common.reasonRequired')}
      icon={command ? COMMAND_ICON[command] : undefined}
      footer={<>
        <Button onClick={close}>{t('common.cancel')}</Button>
        {command && <Button variant={COMMAND_VARIANT[command]} loading={busy} disabled={invalid} icon={COMMAND_ICON[command]} onClick={() => void submit()}>{t(`action.${command}`)}</Button>}
      </>}
    >
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit() }}>
        {command === 'edit' && (
          <div>
            <Field label="Instruction (natural language)" hint="The orchestrator re-plans and produces a new proposal version.">
              <textarea data-autofocus className="input min-h-24" value={instruction} onChange={(e) => setInstruction(e.target.value)} placeholder="e.g. Prefer a single delivery even if it arrives a day later" />
            </Field>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {EDIT_SUGGESTIONS.map((s) => (
                <button key={s} type="button" onClick={() => { setInstruction(s); if (!reason) setReason(s) }}
                  className={cx('rounded-full px-2.5 py-1 text-xs ring-1 transition-colors', instruction === s ? 'bg-indigo-500/15 text-accent ring-indigo-500/40' : 'text-muted ring-line hover:text-fg hover:ring-line-strong')}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {command === 'reassign' && (
          <Field label="Assignee">
            <input data-autofocus className="input" value={assignee} onChange={(e) => setAssignee(e.target.value)} placeholder="credit.manager@contoso-demo.example" />
          </Field>
        )}
        <Field label={t('common.reason')}>
          <textarea {...(command !== 'edit' && command !== 'reassign' ? { 'data-autofocus': true } : {})} className="input min-h-20" value={reason} onChange={(e) => setReason(e.target.value)}
            placeholder={command === 'approve' ? 'e.g. Options reviewed, split delivery acceptable for the customer' : 'Why are you taking this action?'} />
        </Field>
        {error && <p role="alert" className="rounded-lg bg-rose-500/10 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-500/25 dark:text-rose-300">{error}</p>}
      </form>
    </Dialog>
  )
}
