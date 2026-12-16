import { endpoints, normalizeSettings } from './endpoints'
import { useLive } from '../store/live'
import type {
  Alert, EstateChange, HelloEvent, Kpis, RequestSummary, Settings, StepEvent, ThreadMessage, ToastEvent,
} from './types'
import { queryClient } from './queryClient'

let snapshotInFlight: Promise<void> | null = null

/** Loads every live collection in parallel; marks the API unreachable if all calls fail. */
export function loadSnapshot(): Promise<void> {
  if (snapshotInFlight) return snapshotInFlight
  const live = useLive.getState()
  snapshotInFlight = (async () => {
    const results = await Promise.allSettled([
      endpoints.health().then((h) => live.setHealth(h)),
      endpoints.requests().then((r) => live.loadRequests(r.items)),
      endpoints.kpis().then((k) => live.setKpis(k)),
      endpoints.alerts().then((a) => live.setAlerts(a.items)),
      endpoints.settings().then((s) => live.setSettings(s)),
      endpoints.mailbox().then((m) => live.setMailbox(m.items)),
      endpoints.approvals().then((a) => live.loadRequests(a.items)),
    ])
    const ok = results.some((r) => r.status === 'fulfilled')
    live.setApiReachable(ok)
    if (ok) live.setSnapshotLoaded(true)
    if (results[0].status === 'rejected') live.setHealth(null)
  })().finally(() => {
    snapshotInFlight = null
  })
  return snapshotInFlight
}

function parse<T>(e: Event): T | null {
  try {
    return JSON.parse((e as MessageEvent<string>).data) as T
  } catch {
    return null
  }
}

/** Opens the SSE stream with exponential-backoff reconnection. Returns a disposer. */
export function startStream(): () => void {
  let es: EventSource | null = null
  let attempt = 0
  let timer: number | undefined
  let stopped = false
  let hadConnection = false

  const on = <T,>(name: string, fn: (data: T) => void) => {
    es?.addEventListener(name, (e) => {
      const d = parse<T>(e)
      if (d !== null) fn(d)
    })
  }

  const open = () => {
    if (stopped) return
    const live = useLive.getState()
    live.setConn(hadConnection ? 'reconnecting' : 'connecting')
    es = new EventSource('/api/stream')

    es.onopen = () => {
      attempt = 0
      hadConnection = true
      useLive.getState().setConn('live')
      useLive.getState().setApiReachable(true)
    }
    es.onerror = () => {
      useLive.getState().setConn('reconnecting')
      if (es && es.readyState === EventSource.CLOSED) {
        es.close()
        schedule()
      }
    }

    on<HelloEvent>('hello', (d) => {
      useLive.getState().setConn('live')
      if (d.settings) useLive.getState().setSettings(normalizeSettings(d.settings))
      void loadSnapshot()
    })
    on<RequestSummary>('request.upserted', (r) => {
      useLive.getState().upsertRequest(r, true)
      queryClient.invalidateQueries({ queryKey: ['approval-detail', r.requestId] })
    })
    on<StepEvent>('request.step', (d) => {
      useLive.getState().applyStep(d.requestId, d.step)
    })
    on<Alert>('alert.raised', (a) => useLive.getState().upsertAlert(a, true))
    on<Alert>('alert.updated', (a) => useLive.getState().upsertAlert(a, false))
    on<Kpis>('kpis', (k) => useLive.getState().setKpis(k))
    on<Settings>('settings', (s) => useLive.getState().setSettings(normalizeSettings(s)))
    on<ThreadMessage>('mail', (m) => useLive.getState().addMail(m))
    on<EstateChange>('estate.changed', (e) => {
      useLive.getState().estateChanged(e)
      queryClient.invalidateQueries({ queryKey: ['estate', e.system, e.collection] })
    })
    on<ToastEvent>('toast', (t) => useLive.getState().pushToast(t))
  }

  const schedule = () => {
    if (stopped) return
    window.clearTimeout(timer)
    const delay = Math.min(30000, 1000 * 2 ** Math.min(attempt, 5)) + Math.random() * 500
    attempt++
    timer = window.setTimeout(open, delay)
  }

  open()

  return () => {
    stopped = true
    window.clearTimeout(timer)
    es?.close()
  }
}
