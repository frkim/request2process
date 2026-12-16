import { create } from 'zustand'
import type {
  Alert, EstateChange, Health, Kpis, RequestSummary, Settings, State, Step, ThreadMessage, ToastEvent,
} from '../api/types'
import { STATE_TONE, STEP_TONE, type Tone } from '../utils/meta'

export type ConnStatus = 'connecting' | 'live' | 'reconnecting'

export interface ActivityItem {
  id: string
  at: string
  kind: 'transition' | 'step' | 'alert' | 'mail' | 'estate' | 'toast' | 'new'
  title: string
  detail?: string
  requestId?: string | null
  tone: Tone
}

export interface Pulse { key: string; from: State; to: State; requestId: string }
export interface Toast extends ToastEvent { id: string }

interface LiveState {
  conn: ConnStatus
  apiReachable: boolean
  snapshotLoaded: boolean
  health: Health | null
  requests: Record<string, RequestSummary>
  kpis: Kpis | null
  kpiHistory: Kpis[]
  alerts: Alert[]
  settings: Settings | null
  mailbox: ThreadMessage[]
  mailboxLoaded: boolean
  activity: ActivityItem[]
  pulses: Pulse[]
  toasts: Toast[]
  stepTick: Record<string, number>
  estateTick: Record<string, number>
  estateRecent: Record<string, number>
  setConn: (c: ConnStatus) => void
  setApiReachable: (v: boolean) => void
  setSnapshotLoaded: (v: boolean) => void
  setHealth: (h: Health | null) => void
  loadRequests: (items: RequestSummary[]) => void
  upsertRequest: (r: RequestSummary, live?: boolean) => void
  applyStep: (requestId: string, step: Step) => void
  setKpis: (k: Kpis) => void
  setAlerts: (a: Alert[]) => void
  upsertAlert: (a: Alert, live?: boolean) => void
  setSettings: (s: Settings) => void
  setMailbox: (m: ThreadMessage[]) => void
  addMail: (m: ThreadMessage) => void
  estateChanged: (e: EstateChange) => void
  pushToast: (t: ToastEvent) => void
  dismissToast: (id: string) => void
  removePulse: (key: string) => void
}

let seq = 0
const uid = (p: string) => `${p}-${Date.now().toString(36)}-${(seq++).toString(36)}`
const MAX_ACTIVITY = 60
const MAX_REQUESTS = 600

function pushActivity(list: ActivityItem[], item: Omit<ActivityItem, 'id'>): ActivityItem[] {
  return [{ ...item, id: uid('act') }, ...list].slice(0, MAX_ACTIVITY)
}

function trim(map: Record<string, RequestSummary>): Record<string, RequestSummary> {
  const keys = Object.keys(map)
  if (keys.length <= MAX_REQUESTS) return map
  const sorted = keys.sort((a, b) => map[b].updatedAt.localeCompare(map[a].updatedAt)).slice(0, MAX_REQUESTS)
  return Object.fromEntries(sorted.map((k) => [k, map[k]]))
}

export const useLive = create<LiveState>()((set, get) => ({
  conn: 'connecting',
  apiReachable: true,
  snapshotLoaded: false,
  health: null,
  requests: {},
  kpis: null,
  kpiHistory: [],
  alerts: [],
  settings: null,
  mailbox: [],
  mailboxLoaded: false,
  activity: [],
  pulses: [],
  toasts: [],
  stepTick: {},
  estateTick: {},
  estateRecent: {},

  setConn: (conn) => set({ conn }),
  setApiReachable: (apiReachable) => set({ apiReachable }),
  setSnapshotLoaded: (snapshotLoaded) => set({ snapshotLoaded }),
  setHealth: (health) => set({ health }),

  loadRequests: (items) => set((s) => {
    const next = { ...s.requests }
    for (const r of items) {
      const prev = next[r.requestId]
      if (!prev || prev.updatedAt <= r.updatedAt) next[r.requestId] = r
    }
    return { requests: trim(next) }
  }),

  upsertRequest: (r, live = true) => set((s) => {
    const prev = s.requests[r.requestId]
    if (prev && prev.updatedAt > r.updatedAt) return {}
    const patch: Partial<LiveState> = { requests: trim({ ...s.requests, [r.requestId]: r }) }
    if (live) {
      if (!prev) {
        patch.activity = pushActivity(s.activity, {
          at: r.updatedAt, kind: 'new', title: `${r.requestId} received`,
          detail: `${r.requester.displayName || r.requester.name} · ${r.subject}`, requestId: r.requestId, tone: 'accent',
        })
      } else if (prev.state !== r.state) {
        const pulse: Pulse = { key: uid('p'), from: prev.state, to: r.state, requestId: r.requestId }
        patch.pulses = [...s.pulses, pulse].slice(-40)
        patch.activity = pushActivity(s.activity, {
          at: r.updatedAt, kind: 'transition', title: `${r.requestId} → ${r.state}`,
          detail: r.currentStep ?? r.subject, requestId: r.requestId, tone: STATE_TONE[r.state],
        })
        window.setTimeout(() => get().removePulse(pulse.key), 1800)
      }
    }
    return patch
  }),

  applyStep: (requestId, step) => set((s) => {
    const patch: Partial<LiveState> = { stepTick: { ...s.stepTick, [requestId]: (s.stepTick[requestId] ?? 0) + 1 } }
    if (step.status === 'succeeded' || step.status === 'failed' || step.status === 'running') {
      patch.activity = pushActivity(s.activity, {
        at: step.endedAt ?? step.startedAt ?? new Date().toISOString(), kind: 'step',
        title: `${step.label}`,
        detail: `${requestId} · ${step.agentId} · ${step.status}${step.outcome ? ` — ${step.outcome}` : ''}`,
        requestId, tone: STEP_TONE[step.status],
      })
    }
    return patch
  }),

  setKpis: (k) => set((s) => ({ kpis: k, kpiHistory: [...s.kpiHistory, k].slice(-40) })),

  setAlerts: (alerts) => set({ alerts }),

  upsertAlert: (a, live = true) => set((s) => {
    const exists = s.alerts.some((x) => x.alertId === a.alertId)
    const alerts = exists ? s.alerts.map((x) => (x.alertId === a.alertId ? a : x)) : [a, ...s.alerts]
    const patch: Partial<LiveState> = { alerts }
    if (live && !exists) {
      patch.activity = pushActivity(s.activity, {
        at: a.raisedAt, kind: 'alert', title: a.title, detail: a.detail, requestId: a.requestId,
        tone: a.severity === 'critical' ? 'danger' : a.severity === 'warning' ? 'warning' : 'info',
      })
    }
    return patch
  }),

  setSettings: (settings) => set({ settings }),

  setMailbox: (mailbox) => set({ mailbox, mailboxLoaded: true }),

  addMail: (m) => set((s) => {
    if (s.mailbox.some((x) => x.messageId === m.messageId)) return {}
    return {
      mailbox: [m, ...s.mailbox].slice(0, 300),
      activity: pushActivity(s.activity, {
        at: m.at, kind: 'mail', title: m.subject,
        detail: m.direction === 'inbound' ? m.from : m.to, requestId: m.requestId, tone: m.direction === 'inbound' ? 'info' : 'success',
      }),
    }
  }),

  estateChanged: (e) => set((s) => {
    const key = `${e.system}/${e.collection}`
    return {
      estateTick: { ...s.estateTick, [key]: (s.estateTick[key] ?? 0) + 1 },
      estateRecent: { ...s.estateRecent, [`${key}/${e.id}`]: Date.now() },
      activity: pushActivity(s.activity, {
        at: e.at, kind: 'estate', title: `${e.system.toUpperCase()} · ${e.collection} ${e.action}`,
        detail: e.id, tone: e.action === 'created' ? 'success' : 'info',
      }),
    }
  }),

  pushToast: (t) => {
    const id = uid('t')
    set((s) => ({ toasts: [...s.toasts, { ...t, id }].slice(-5) }))
    window.setTimeout(() => get().dismissToast(id), t.level === 'error' ? 9000 : 5500)
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
  removePulse: (key) => set((s) => ({ pulses: s.pulses.filter((p) => p.key !== key) })),
}))

export const toast = (t: ToastEvent) => useLive.getState().pushToast(t)
