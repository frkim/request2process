import type { AutonomyLevel, Finding, RequestLine, SlaStatus, State, Step } from '../api/types'

export type Tone = 'neutral' | 'info' | 'accent' | 'waiting' | 'warning' | 'success' | 'danger'

export const TONE: Record<Tone, { chip: string; dot: string; text: string; hex: string; soft: string }> = {
  neutral: {
    chip: 'bg-slate-500/10 text-slate-700 ring-slate-500/20 dark:text-slate-300',
    dot: 'bg-slate-400', text: 'text-slate-600 dark:text-slate-300', hex: '#94a3b8', soft: 'bg-slate-500/10',
  },
  info: {
    chip: 'bg-sky-500/12 text-sky-700 ring-sky-500/25 dark:text-sky-300',
    dot: 'bg-sky-500', text: 'text-sky-600 dark:text-sky-300', hex: '#0ea5e9', soft: 'bg-sky-500/10',
  },
  accent: {
    chip: 'bg-indigo-500/12 text-indigo-700 ring-indigo-500/25 dark:text-indigo-300',
    dot: 'bg-indigo-500', text: 'text-indigo-600 dark:text-indigo-300', hex: '#6366f1', soft: 'bg-indigo-500/10',
  },
  waiting: {
    chip: 'bg-violet-500/12 text-violet-700 ring-violet-500/25 dark:text-violet-300',
    dot: 'bg-violet-500', text: 'text-violet-600 dark:text-violet-300', hex: '#8b5cf6', soft: 'bg-violet-500/10',
  },
  warning: {
    chip: 'bg-amber-500/15 text-amber-800 ring-amber-500/30 dark:text-amber-300',
    dot: 'bg-amber-500', text: 'text-amber-700 dark:text-amber-300', hex: '#f59e0b', soft: 'bg-amber-500/10',
  },
  success: {
    chip: 'bg-emerald-500/12 text-emerald-700 ring-emerald-500/25 dark:text-emerald-300',
    dot: 'bg-emerald-500', text: 'text-emerald-700 dark:text-emerald-300', hex: '#10b981', soft: 'bg-emerald-500/10',
  },
  danger: {
    chip: 'bg-rose-500/12 text-rose-700 ring-rose-500/25 dark:text-rose-300',
    dot: 'bg-rose-500', text: 'text-rose-700 dark:text-rose-300', hex: '#f43f5e', soft: 'bg-rose-500/10',
  },
}

export const STATES: State[] = ['Received', 'Qualified', 'Extracted', 'Enriched', 'Checked', 'ProposalReady', 'AwaitingRequester',
  'AwaitingApproval', 'Escalated', 'Executing', 'Executed', 'Failed', 'Replied', 'Closed', 'Rejected']

export const STATE_TONE: Record<State, Tone> = {
  Received: 'info', Qualified: 'info', Extracted: 'info', Enriched: 'info', Checked: 'accent', ProposalReady: 'accent',
  AwaitingRequester: 'waiting', AwaitingApproval: 'waiting', Escalated: 'warning', Executing: 'info', Executed: 'success',
  Failed: 'danger', Rejected: 'danger', Replied: 'success', Closed: 'neutral',
}

export const TERMINAL: State[] = ['Closed', 'Rejected']
export const WAITING: State[] = ['AwaitingApproval', 'AwaitingRequester', 'Escalated', 'Failed']

export function isInFlight(s: State): boolean {
  return !TERMINAL.includes(s) && !WAITING.includes(s) && s !== 'Replied'
}

export const SLA_TONE: Record<SlaStatus, Tone> = { ok: 'success', 'at-risk': 'warning', breached: 'danger' }

export const AUTONOMY_TONE: Record<AutonomyLevel, Tone> = {
  autonomous: 'success', 'simple-approval': 'accent', 'expert-approval': 'waiting', escalation: 'warning',
}

export const SEVERITY_TONE: Record<Finding['severity'], Tone> = { low: 'info', medium: 'warning', high: 'danger', critical: 'danger' }
export const SEVERITY_RANK: Record<Finding['severity'], number> = { critical: 0, high: 1, medium: 2, low: 3 }

export const STEP_TONE: Record<Step['status'], Tone> = {
  pending: 'neutral', running: 'info', succeeded: 'success', failed: 'danger', skipped: 'neutral', waiting: 'waiting',
}

export const LINE_STATUS_TONE: Record<RequestLine['status'], Tone> = {
  pending: 'neutral', ok: 'success', substituted: 'accent', reallocated: 'info', split: 'info', backordered: 'warning',
  'needs-approval': 'waiting', rejected: 'danger', confirmed: 'success',
}

export const AVAILABILITY_TONE: Record<RequestLine['availability'], Tone> = {
  available: 'success', partial: 'warning', unavailable: 'danger', unknown: 'neutral',
}
