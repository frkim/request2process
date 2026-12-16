import type { Command, Role } from './types'
import { useUi } from '../store/ui'

export class ApiError extends Error {
  status: number
  title: string
  detail: string
  type: string | null

  constructor(status: number, title: string, detail: string, type: string | null = null) {
    super(detail ? `${title}: ${detail}` : title)
    this.status = status
    this.title = title
    this.detail = detail
    this.type = type
  }
}

export function correlationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    return (c === 'x' ? r : (r & 0x3) | 0x8).toString(16)
  })
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  query?: Record<string, string | number | boolean | undefined | null>
}

export function buildQuery(query?: RequestOptions['query']): string {
  if (!query) return ''
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null || v === '') continue
    p.set(k, String(v))
  }
  const s = p.toString()
  return s ? `?${s}` : ''
}

export async function api<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { user, role } = useUi.getState()
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'X-Demo-User': user,
    'X-Demo-Role': role,
    'X-Correlation-Id': correlationId(),
  }
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(`/api${path}${buildQuery(opts.query)}`, {
      method: opts.method ?? 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
    })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError(0, 'Network error', 'The control tower API is unreachable.')
  }
  if (!res.ok) {
    let title = res.statusText || `HTTP ${res.status}`
    let detail = ''
    let type: string | null = null
    try {
      const text = await res.text()
      if (text) {
        try {
          const p = JSON.parse(text) as { title?: string; detail?: unknown; type?: string; message?: string }
          title = p.title ?? title
          type = p.type ?? null
          if (typeof p.detail === 'string') detail = p.detail
          else if (Array.isArray(p.detail)) detail = p.detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join('; ')
          else if (p.message) detail = p.message
        } catch {
          detail = text.slice(0, 300)
        }
      }
    } catch {
      /* ignore body errors */
    }
    throw new ApiError(res.status, title, detail, type)
  }
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') ?? ''
  if (!ct.includes('json')) {
    throw new ApiError(502, 'Unexpected response', 'The API returned a non-JSON response.')
  }
  return (await res.json()) as T
}

/** Commands allowed per role (contract 5.2, FR-25). */
export const ROLE_COMMANDS: Record<Role, Command[]> = {
  viewer: [],
  auditor: [],
  operator: ['retry', 'reassign', 'comment', 'cancel'],
  approver: ['approve', 'edit', 'reject', 'comment'],
  owner: ['comment'],
  admin: ['approve', 'edit', 'reject', 'retry', 'reassign', 'cancel', 'comment', 'replay'],
}

export function errorMessage(e: unknown): { title: string; detail: string } {
  if (e instanceof ApiError) {
    const prefix = e.status ? `${e.status} · ` : ''
    return { title: `${prefix}${e.title}`, detail: e.detail }
  }
  if (e instanceof Error) return { title: 'Error', detail: e.message }
  return { title: 'Error', detail: String(e) }
}
