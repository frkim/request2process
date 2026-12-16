import { api } from './client'
import type {
  Alert, AgentInfo, AppConfig, AssistantAnswer, AuditRecord, CommandBody, EstateCollection, EstateSystem, Health,
  IntakeTestBody, IntakeTestResult, Kpis, RequestDetail, RequestFilters, RequestSummary, RequestType, Scenario, Settings,
  ThreadMessage,
} from './types'

// Some serialisers camel-case `a2a_enabled` as `a2AEnabled`; accept both and answer in the server's own spelling.
let a2aKey: 'a2aEnabled' | 'a2AEnabled' = 'a2aEnabled'

export function normalizeSettings(s: Settings): Settings {
  const raw = s as Settings & { a2AEnabled?: boolean }
  if (raw && raw.a2aEnabled === undefined && raw.a2AEnabled !== undefined) {
    a2aKey = 'a2AEnabled'
    return { ...raw, a2aEnabled: raw.a2AEnabled }
  }
  return s
}

function denormalizeSettings(patch: Partial<Settings>): Record<string, unknown> {
  if (a2aKey === 'a2aEnabled' || patch.a2aEnabled === undefined) return patch
  const { a2aEnabled, ...rest } = patch
  return { ...rest, a2AEnabled: a2aEnabled }
}

export const endpoints = {
  health: () => api<Health>('/health'),
  requests: (filters: RequestFilters = {}) =>
    api<{ items: RequestSummary[]; total: number }>('/requests', { query: { limit: 200, ...filters } }),
  request: (id: string, signal?: AbortSignal) => api<RequestDetail>(`/requests/${encodeURIComponent(id)}`, { signal }),
  command: (id: string, body: CommandBody) =>
    api<RequestDetail>(`/requests/${encodeURIComponent(id)}/commands`, { method: 'POST', body }),
  approvals: () => api<{ items: RequestSummary[] }>('/approvals'),
  alerts: (acknowledged?: boolean) => api<{ items: Alert[] }>('/alerts', { query: { acknowledged } }),
  ackAlert: (id: string) => api<Alert>(`/alerts/${encodeURIComponent(id)}/ack`, { method: 'POST' }),
  kpis: () => api<Kpis>('/kpis'),
  agents: () => api<{ items: AgentInfo[] }>('/agents'),
  audit: (requestId?: string, limit = 300) =>
    api<{ records: AuditRecord[]; chainValid: boolean }>('/audit', { query: { requestId, limit } }),
  config: () => api<AppConfig>('/config'),
  settings: () => api<Settings>('/settings').then(normalizeSettings),
  putSettings: (patch: Partial<Settings>) => api<Settings>('/settings', { method: 'PUT', body: denormalizeSettings(patch) }).then(normalizeSettings),
  autonomy: (type: RequestType, paused: boolean, reason: string) =>
    api<Settings>(`/autonomy/${encodeURIComponent(type)}`, { method: 'POST', body: { paused, reason } }).then(normalizeSettings),
  scenarios: () => api<{ items: Scenario[] }>('/scenarios'),
  runScenario: (id: string, body: { variant?: string; profile?: string }) =>
    api<{ requestId: string }>(`/scenarios/${encodeURIComponent(id)}/run`, { method: 'POST', body }),
  reset: () => api<{ ok: boolean; durationMs: number }>('/demo/reset', { method: 'POST', body: {} }),
  intakeTest: (body: IntakeTestBody) => api<IntakeTestResult>('/intake/test', { method: 'POST', body }),
  ask: (question: string, language: 'fr' | 'en') =>
    api<AssistantAnswer>('/assistant/ask', { method: 'POST', body: { question, language } }),
  mailbox: () => api<{ items: ThreadMessage[] }>('/mailbox'),
  estateSystems: async (): Promise<EstateSystem[]> => {
    const r = await api<EstateSystem[] | { items?: EstateSystem[]; systems?: EstateSystem[] }>('/estate/systems')
    if (Array.isArray(r)) return r
    return r.items ?? r.systems ?? []
  },
  estateCollection: (system: string, collection: string, limit = 200) =>
    api<EstateCollection>(`/estate/${encodeURIComponent(system)}/${encodeURIComponent(collection)}`, { query: { limit } }),
}
