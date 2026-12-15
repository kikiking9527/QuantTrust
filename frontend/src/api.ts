/**
 * Typed client for the QuantTrust backend.
 *
 * Types mirror `backend/app/schemas.py` exactly. Nothing here invents values:
 * chain status is always whatever the backend reports, and no explorer link is
 * synthesised (the ME explorer URL template is still unverified).
 */

export type ChainMode = 'mock' | 'live' | 'disabled'
export type ChainStatus = 'offchain' | 'mock' | 'pending' | 'confirmed' | 'failed'
export type AgentStatus = 'active' | 'disabled'
export type AuditOutcome = 'success' | 'denied'

export interface Health {
  status: string
  chain_adapter: string
  chain_mode: ChainMode
  chain_write_available: boolean
}

export interface ApiStatus {
  service: string
  api_version: string
  chain_mode: ChainMode
  chain_write_available: boolean
}

export interface AgentRead {
  id: string
  owner_id: string
  name: string
  description: string
  version: string
  capabilities: string[]
  status: AgentStatus
  created_at: string
  chain_agent_id: string | null
  chain_tx_hash: string | null
  chain_mode: ChainMode
}

export interface PermissionRead {
  id: string
  agent_id: string
  owner_id: string
  action: string
  resource: string
  expires_at: string | null
  revoked_at: string | null
  created_at: string
  chain_permission_ref: string | null
  chain_tx_hash: string | null
  chain_mode: ChainMode
}

export interface AuditRead {
  id: string
  agent_id: string
  action: string
  resource: string
  outcome: AuditOutcome
  reason: string | null
  permission_id: string | null
  authorization: Array<Record<string, unknown>> | null
  report: Record<string, unknown> | null
  report_sha256: string
  created_at: string
  chain_status: ChainStatus
  chain_tx_hash: string | null
  chain_event_ref: string | null
  is_mock: boolean
}

export interface TaskResponse {
  report: Record<string, unknown>
  audit: AuditRead
  chain_status: ChainStatus
  is_mock: boolean
}

export interface VerifyResponse {
  audit_id: string
  chain_status: ChainStatus
  is_mock: boolean
  digest_match: boolean
  verified: boolean
  verification_scope: string
  stored_digest: string
  recomputed_digest: string | null
  has_mock_anchor: boolean
  onchain_verified: boolean
  onchain_digest: string | null
  onchain_error: string | null
  message: string | null
}

export interface AgentCreateInput {
  name: string
  description?: string
  version?: string
  capabilities?: string[]
}

export interface PermissionCreateInput {
  action: string
  resource: string
  expires_at?: string | null
}

export interface TaskInput {
  task: 'analyze_public_market_snapshot'
  symbol: string
  idempotency_key: string
}

/** A backend or transport failure, normalized for display. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  /** Extra structured fields from the backend (e.g. denial reason, missing scopes). */
  readonly details: Record<string, unknown>

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

const apiBase = (import.meta.env.VITE_API_BASE ?? '').replace(/\/+$/, '')
const DEFAULT_TIMEOUT_MS = 15000

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

/** Map FastAPI's error shapes (object detail, string detail, 422 array). */
function toApiError(status: number, body: unknown): ApiError {
  if (isRecord(body) && isRecord(body.detail)) {
    const detail = body.detail
    const code = typeof detail.code === 'string' ? detail.code : 'error'
    const message = typeof detail.message === 'string' ? detail.message : code
    const { code: _code, message: _message, ...details } = detail
    return new ApiError(status, code, message, details)
  }
  if (isRecord(body) && typeof body.detail === 'string') {
    return new ApiError(status, 'error', body.detail)
  }
  if (isRecord(body) && Array.isArray(body.detail)) {
    const messages = body.detail
      .map((item) => (isRecord(item) && typeof item.msg === 'string' ? item.msg : null))
      .filter((msg): msg is string => msg !== null)
    return new ApiError(status, 'validation_error', messages.join('; ') || 'Invalid request.')
  }
  return new ApiError(status, 'error', `Request failed with HTTP ${status}.`)
}

async function requestRaw<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs: number = DEFAULT_TIMEOUT_MS,
): Promise<{ data: T; status: number }> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(init.body ? { 'Content-Type': 'application/json' } : {}),
        ...init.headers,
      },
    })
  } catch (cause) {
    const aborted = cause instanceof DOMException && cause.name === 'AbortError'
    throw new ApiError(
      0,
      aborted ? 'timeout' : 'network_error',
      aborted
        ? `Request to ${path} timed out after ${timeoutMs / 1000}s.`
        : `Cannot reach the backend at ${apiBase || window.location.origin}${path}.`,
    )
  } finally {
    clearTimeout(timer)
  }

  const text = await response.text()
  let body: unknown = null
  if (text) {
    try {
      body = JSON.parse(text)
    } catch {
      body = null
    }
  }

  if (!response.ok) throw toApiError(response.status, body)
  return { data: body as T, status: response.status }
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs: number = DEFAULT_TIMEOUT_MS,
): Promise<T> {
  const { data } = await requestRaw<T>(path, init, timeoutMs)
  return data
}

/** Task result plus the HTTP status: 201 = new execution, 200 = idempotent replay. */
export interface TaskExecution {
  data: TaskResponse
  status: number
}

export const api = {
  health: () => request<Health>('/health'),
  status: () => request<ApiStatus>('/api/status'),

  listAgents: () => request<AgentRead[]>('/api/agents'),
  createAgent: (input: AgentCreateInput) =>
    request<AgentRead>('/api/agents', { method: 'POST', body: JSON.stringify(input) }),
  disableAgent: (agentId: string) =>
    request<AgentRead>(`/api/agents/${encodeURIComponent(agentId)}/disable`, { method: 'POST' }),

  listPermissions: (agentId: string) =>
    request<PermissionRead[]>(`/api/agents/${encodeURIComponent(agentId)}/permissions`),
  grantPermission: (agentId: string, input: PermissionCreateInput) =>
    request<PermissionRead>(`/api/agents/${encodeURIComponent(agentId)}/permissions`, {
      method: 'POST',
      body: JSON.stringify(input),
    }),
  revokePermission: (permissionId: string) =>
    request<PermissionRead>(`/api/permissions/${encodeURIComponent(permissionId)}`, {
      method: 'DELETE',
    }),

  listAudits: (agentId: string, limit = 50) =>
    request<AuditRead[]>(
      `/api/agents/${encodeURIComponent(agentId)}/audit?limit=${encodeURIComponent(String(limit))}`,
    ),
  getAudit: (auditId: string) => request<AuditRead>(`/api/audit/${encodeURIComponent(auditId)}`),
  verifyAudit: (auditId: string) =>
    request<VerifyResponse>(`/api/audit/${encodeURIComponent(auditId)}/verify`, { method: 'POST' }),

  runTask: async (agentId: string, input: TaskInput): Promise<TaskExecution> => {
    const { data, status } = await requestRaw<TaskResponse>(
      `/api/agents/${encodeURIComponent(agentId)}/tasks`,
      { method: 'POST', body: JSON.stringify(input) },
    )
    return { data, status }
  },
}

/** Client-side idempotency key; the backend replays instead of double-executing. */
export function newIdempotencyKey(): string {
  // crypto.randomUUID needs a secure context (https or localhost). Fall back to
  // getRandomValues so a plain-http static deploy does not crash the panel.
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `demo-${crypto.randomUUID()}`
  }
  const bytes = new Uint8Array(16)
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    crypto.getRandomValues(bytes)
  } else {
    for (let index = 0; index < bytes.length; index += 1) {
      bytes[index] = Math.floor(Math.random() * 256)
    }
  }
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  return `demo-${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}
