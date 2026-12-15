<script setup lang="ts">
import { ref, watch } from 'vue'
import {
  api,
  ApiError,
  type AgentRead,
  type AuditRead,
  type VerifyResponse,
} from '../api'
import { chainStatusBadge, formatUtc, outcomeBadge, prettyJson, shortHash } from '../ui'
import StatusPill from './StatusPill.vue'

const props = defineProps<{
  agent: AgentRead | null
  audits: AuditRead[]
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{ refresh: []; verified: [ok: boolean] }>()

const openId = ref<string | null>(null)
const detail = ref<AuditRead | null>(null)
const detailLoading = ref(false)
const detailError = ref<string | null>(null)
const verification = ref<VerifyResponse | null>(null)
const verifying = ref(false)
const verifyError = ref<string | null>(null)

watch(
  () => props.agent?.id,
  () => {
    openId.value = null
    detail.value = null
    verification.value = null
    detailError.value = null
    verifyError.value = null
  },
)

function toMessage(cause: unknown): string {
  return cause instanceof ApiError ? cause.message : String(cause)
}

function verifyLabel(verification: VerifyResponse): string {
  if (verification.onchain_verified) return 'VERIFIED (ON-CHAIN READBACK)'
  if (verification.verified) return 'VERIFIED (LOCAL MOCK)'
  return 'NOT VERIFIED'
}

async function inspect(auditId: string) {
  if (openId.value === auditId) {
    openId.value = null
    detail.value = null
    verification.value = null
    return
  }
  openId.value = auditId
  detail.value = null
  verification.value = null
  detailError.value = null
  verifyError.value = null
  detailLoading.value = true
  try {
    detail.value = await api.getAudit(auditId)
  } catch (cause) {
    detailError.value = toMessage(cause)
  } finally {
    detailLoading.value = false
  }
}

async function verify(auditId: string) {
  if (verifying.value) return
  verifying.value = true
  verifyError.value = null
  try {
    verification.value = await api.verifyAudit(auditId)
    emit('verified', verification.value.digest_match)
  } catch (cause) {
    verifyError.value = toMessage(cause)
  } finally {
    verifying.value = false
  }
}

const authorizationRows = (audit: AuditRead): Array<Record<string, unknown>> =>
  Array.isArray(audit.authorization) ? audit.authorization : []
</script>

<template>
  <section class="card">
    <div class="card-header">
      <h2 class="card-title">Audit trail · {{ props.audits.length }}</h2>
      <button class="tiny ghost" :disabled="props.loading || !props.agent" @click="emit('refresh')">
        Refresh
      </button>
    </div>

    <p v-if="!props.agent" class="empty">Select an agent to see its audit events.</p>
    <template v-else>
      <div v-if="props.loading" class="empty">Loading audit events…</div>
      <div v-else-if="props.error" class="banner error">{{ props.error }}</div>
      <div v-else-if="props.audits.length === 0" class="empty">
        No audit events yet. Execute a task (allowed or denied) to create one.
      </div>

      <ul v-else class="timeline">
        <li v-for="audit in props.audits" :key="audit.id" class="entry">
          <div class="entry-main">
            <div class="row">
              <StatusPill
                :label="outcomeBadge(audit.outcome).label"
                :tone="outcomeBadge(audit.outcome).tone"
              />
              <code>{{ audit.action }}</code>
              <span class="muted small">on</span>
              <code>{{ audit.resource }}</code>
              <StatusPill
                :label="chainStatusBadge(audit.chain_status, audit.is_mock).label"
                :tone="chainStatusBadge(audit.chain_status, audit.is_mock).tone"
                :title="chainStatusBadge(audit.chain_status, audit.is_mock).title"
              />
            </div>
            <div class="row meta">
              <span class="muted small mono">{{ formatUtc(audit.created_at) }}</span>
              <span v-if="audit.report_sha256" class="muted small mono" :title="audit.report_sha256">
                sha256 {{ shortHash(audit.report_sha256) }}
              </span>
              <span v-else class="muted small mono">no digest (denied, no report)</span>
              <span v-if="audit.reason" class="muted small">reason: {{ audit.reason }}</span>
            </div>
          </div>
          <div class="row entry-actions">
            <button class="tiny ghost" @click="inspect(audit.id)">
              {{ openId === audit.id ? 'Hide' : 'Inspect' }}
            </button>
            <button
              class="tiny"
              :disabled="verifying && openId === audit.id"
              @click="() => { if (openId !== audit.id) inspect(audit.id); verify(audit.id) }"
            >
              Verify
            </button>
          </div>

          <div v-if="openId === audit.id" class="detail">
            <div v-if="detailLoading" class="muted small">Loading record…</div>
            <div v-else-if="detailError" class="banner error">{{ detailError }}</div>

            <div v-if="verification" class="subpanel verify">
              <div class="row">
                <StatusPill
                  :label="verifyLabel(verification)"
                  :tone="verification.onchain_verified ? 'ok' : 'warn'"
                  :title="
                    verification.onchain_verified
                      ? 'The anchored digest was read back from the contract and matches.'
                      : 'No independent chain check succeeded for this record.'
                  "
                />
                <span class="muted small mono">scope: {{ verification.verification_scope }}</span>
              </div>
              <table class="data">
                <tbody>
                  <tr>
                    <th>Digest match</th>
                    <td class="mono">{{ verification.digest_match ? 'yes' : 'no' }}</td>
                  </tr>
                  <tr>
                    <th>Stored digest</th>
                    <td class="hash">{{ verification.stored_digest || '—' }}</td>
                  </tr>
                  <tr>
                    <th>Recomputed</th>
                    <td class="hash">{{ verification.recomputed_digest ?? '—' }}</td>
                  </tr>
                  <tr>
                    <th>Chain status</th>
                    <td class="mono">{{ verification.chain_status }}</td>
                  </tr>
                  <tr>
                    <th>Independent chain check</th>
                    <td class="mono">
                      {{ verification.onchain_verified ? 'yes (read back)' : 'no' }}
                      <span v-if="verification.onchain_error" class="muted small">
                        · {{ verification.onchain_error }}
                      </span>
                    </td>
                  </tr>
                  <tr v-if="verification.onchain_digest">
                    <th>On-chain digest</th>
                    <td class="hash">{{ verification.onchain_digest }}</td>
                  </tr>
                </tbody>
              </table>
              <p v-if="verification.message" class="note">{{ verification.message }}</p>
              <p v-if="verification.onchain_verified" class="note">
                The contract returned this digest for the audit id, and it matches the stored
                report digest. This proves the commitment exists on the configured chain and was
                written by the contract's authorized writer — it does not prove the report is
                correct or that the timestamp is truthful.
              </p>
              <p v-else class="note">
                This result compares the stored report with the stored digest. It is
                <strong>not</strong> a chain verification: the anchor is
                <code>{{ verification.chain_status }}</code>, so no matching record was read back
                from a contract.
              </p>
            </div>
            <div v-else-if="verifyError" class="banner error">{{ verifyError }}</div>

            <template v-if="detail">
              <table class="data">
                <tbody>
                  <tr>
                    <th>Audit id</th>
                    <td class="mono small">{{ detail.id }}</td>
                  </tr>
                  <tr>
                    <th>Chain ref</th>
                    <td class="mono small">
                      {{ detail.chain_tx_hash ?? 'none' }}
                      <span class="muted">· event {{ detail.chain_event_ref ?? 'none' }}</span>
                    </td>
                  </tr>
                  <tr>
                    <th>Authorization</th>
                    <td>
                      <ul v-if="authorizationRows(detail).length" class="auth">
                        <li v-for="(decision, index) in authorizationRows(detail)" :key="index">
                          <code>{{ String(decision.action) }}</code>
                          <span class="muted">→</span>
                          <code>{{ String(decision.allowed) }}</code>
                          <span v-if="decision.reason" class="muted small">
                            ({{ String(decision.reason) }})
                          </span>
                        </li>
                      </ul>
                      <span v-else class="muted small">No authorization decisions recorded.</span>
                    </td>
                  </tr>
                </tbody>
              </table>

              <div v-if="detail.report">
                <p class="card-title">Canonical report (off-chain)</p>
                <pre class="code">{{ prettyJson(detail.report) }}</pre>
              </div>
              <p v-else class="muted small">
                Denied events carry no report body, so there is nothing to hash.
              </p>
            </template>
          </div>
        </li>
      </ul>

      <p class="note">
        Explorer links are intentionally omitted: the ME Network testnet explorer URL template is
        still unverified, and a guessed link would be worse than none.
      </p>
    </template>
  </section>
</template>

<style scoped>
.timeline {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
}

.entry {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.entry-main {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.meta {
  gap: 12px;
}

.entry-actions {
  gap: 6px;
}

.detail {
  flex-basis: 100%;
  border-top: 1px solid var(--border);
  margin-top: 6px;
  padding-top: 10px;
  display: grid;
  gap: 10px;
}

.verify {
  display: grid;
  gap: 8px;
}

.auth {
  margin: 0;
  padding-left: 16px;
  font-size: 0.78rem;
  display: grid;
  gap: 2px;
}
</style>
