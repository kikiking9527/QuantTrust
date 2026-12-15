/** Presentation helpers. All labels are explicit about what is (not) on-chain. */

import type { AuditRead, ChainMode, ChainStatus, PermissionRead } from './api'

export type Tone = 'ok' | 'warn' | 'accent' | 'muted' | 'danger'

export interface Badge {
  label: string
  tone: Tone
  title: string
}

/** Chain adapter mode reported by the backend. */
export function chainModeBadge(mode: ChainMode | string | undefined): Badge {
  if (mode === 'mock') {
    return {
      label: 'MOCK',
      tone: 'warn',
      title: 'In-process mock adapter. Nothing is written to ME Network.',
    }
  }
  if (mode === 'live') {
    return {
      label: 'LIVE',
      tone: 'accent',
      title:
        'A real ME Network RPC is configured. Whether a transaction can be sent is shown separately as ANCHOR WRITE.',
    }
  }
  return {
    label: 'DISABLED',
    tone: 'muted',
    title: 'No chain adapter is configured. Audit events stay off-chain.',
  }
}

/** Where a record actually lives. Never upgrade a label without evidence. */
export function chainStatusBadge(
  status: ChainStatus | string | undefined,
  isMock = false,
): Badge {
  if (status === 'mock' || isMock) {
    return {
      label: 'MOCK',
      tone: 'warn',
      title: 'Recorded by the local mock adapter. Not a ME Network transaction.',
    }
  }
  if (status === 'pending') {
    return {
      label: 'PENDING',
      tone: 'accent',
      title: 'Transaction submitted and awaiting confirmation.',
    }
  }
  if (status === 'confirmed') {
    return {
      label: 'CONFIRMED',
      tone: 'ok',
      title:
        'Mined on the configured chain and read back from the contract. ' +
        'Only produced with a live adapter and writes enabled.',
    }
  }
  if (status === 'failed') {
    return {
      label: 'FAILED',
      tone: 'danger',
      title: 'The anchor attempt failed. The record exists off-chain only.',
    }
  }
  return {
    label: 'OFF-CHAIN',
    tone: 'muted',
    title: 'Stored in the local database only. No chain commitment exists.',
  }
}

export function outcomeBadge(outcome: string | undefined): Badge {
  if (outcome === 'success') {
    return { label: 'ALLOWED', tone: 'ok', title: 'Authorized by the backend policy.' }
  }
  return { label: 'DENIED', tone: 'danger', title: 'Rejected by the backend policy.' }
}

export type PermissionState = 'active' | 'revoked' | 'expired'

export function permissionState(
  permission: Pick<PermissionRead, 'expires_at' | 'revoked_at'>,
  now: number = Date.now(),
): PermissionState {
  if (permission.revoked_at) return 'revoked'
  if (permission.expires_at) {
    const expiry = Date.parse(permission.expires_at)
    if (!Number.isNaN(expiry) && expiry <= now) return 'expired'
  }
  return 'active'
}

export function permissionBadge(state: PermissionState): Badge {
  if (state === 'active') return { label: 'ACTIVE', tone: 'ok', title: 'Scope is usable now.' }
  if (state === 'expired') return { label: 'EXPIRED', tone: 'warn', title: 'Past its expiry.' }
  return { label: 'REVOKED', tone: 'danger', title: 'Revoked by the owner.' }
}

/** ISO timestamp -> `YYYY-MM-DD HH:MM:SS UTC` (never local-time guessing). */
export function formatUtc(iso: string | null | undefined): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return `${date.toISOString().slice(0, 19).replace('T', ' ')} UTC`
}

export function shortHash(hash: string | null | undefined, head = 10, tail = 6): string {
  if (!hash) return '—'
  if (hash.length <= head + tail + 1) return hash
  return `${hash.slice(0, head)}…${hash.slice(-tail)}`
}

/** Mock tx hashes are prefixed `MOCK-` by the adapter; surface that plainly. */
export function isMockRef(hash: string | null | undefined): boolean {
  return typeof hash === 'string' && hash.startsWith('MOCK-')
}

export function auditDigest(audit: AuditRead | null | undefined): string {
  if (!audit) return '—'
  return audit.report_sha256 || '—'
}

export function prettyJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}
