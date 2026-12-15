<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  api,
  ApiError,
  newIdempotencyKey,
  type AgentRead,
  type PermissionRead,
  type TaskExecution,
} from '../api'
import { chainStatusBadge, formatUtc, prettyJson } from '../ui'
import StatusPill from './StatusPill.vue'

const props = defineProps<{
  agent: AgentRead | null
  permissions: PermissionRead[]
}>()

const emit = defineEmits<{ executed: [] }>()

const idempotencyKey = ref(newIdempotencyKey())
const symbol = ref('QQQ')
const submitting = ref(false)
const result = ref<TaskExecution | null>(null)
const failure = ref<ApiError | null>(null)

watch(
  () => props.agent?.id,
  () => {
    result.value = null
    failure.value = null
    idempotencyKey.value = newIdempotencyKey()
  },
)

const missingScopes = computed(() => {
  const detail = failure.value?.details.missing_permissions
  return Array.isArray(detail) ? (detail as Array<Record<string, unknown>>) : []
})

const activeScopes = computed(
  () =>
    props.permissions.filter(
      (permission) =>
        !permission.revoked_at &&
        (!permission.expires_at || Date.parse(permission.expires_at) > Date.now()),
    ),
)

async function run() {
  if (!props.agent) return
  submitting.value = true
  failure.value = null
  try {
    result.value = await api.runTask(props.agent.id, {
      task: 'analyze_public_market_snapshot',
      symbol: symbol.value,
      idempotency_key: idempotencyKey.value,
    })
    emit('executed')
  } catch (cause) {
    result.value = null
    failure.value =
      cause instanceof ApiError
        ? cause
        : new ApiError(0, 'unknown', cause instanceof Error ? cause.message : String(cause))
    // A denied call is still recorded as an audit event, so refresh the trail.
    emit('executed')
  } finally {
    submitting.value = false
  }
}

function regenerateKey() {
  idempotencyKey.value = newIdempotencyKey()
  result.value = null
  failure.value = null
}

const replay = computed(() => result.value?.status === 200)
</script>

<template>
  <section class="card">
    <div class="card-header">
      <h2 class="card-title">Protected task</h2>
      <StatusPill
        v-if="result"
        :label="chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).label"
        :tone="chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).tone"
        :title="chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).title"
      />
    </div>

    <p v-if="!props.agent" class="empty">Select an agent to run a protected task.</p>

    <template v-else>
      <div class="stack">
        <div class="row">
          <label class="field grow">
            <span>Task</span>
            <input value="analyze_public_market_snapshot" type="text" readonly />
          </label>
          <label class="field narrow">
            <span>Symbol</span>
            <select v-model="symbol">
              <option value="QQQ">QQQ</option>
            </select>
          </label>
        </div>

        <label class="field">
          <span>Idempotency key</span>
          <input v-model="idempotencyKey" type="text" maxlength="200" />
        </label>

        <div class="spread">
          <div class="row">
            <button class="primary" :disabled="submitting" @click="run">
              {{ submitting ? 'Executing…' : 'Execute task' }}
            </button>
            <button class="ghost" :disabled="submitting" @click="regenerateKey">
              New key
            </button>
          </div>
          <span class="muted small">
            Active scopes:
            <code>{{ activeScopes.length }}</code>
          </span>
        </div>

        <p class="note">
          The backend authorizes this call itself. Re-submitting the same idempotency key returns
          the stored audit event instead of executing and anchoring again.
        </p>
      </div>

      <div v-if="failure" class="banner error result-block">
        <div class="row">
          <StatusPill label="DENIED" tone="danger" />
          <code>{{ failure.code }}</code>
          <span class="muted small">{{ failure.status || '—' }}</span>
        </div>
        <p class="error-line">{{ failure.message }}</p>
        <p v-if="failure.details.reason" class="muted small">
          reason: <code>{{ String(failure.details.reason) }}</code>
        </p>
        <ul v-if="missingScopes.length" class="missing">
          <li v-for="(scope, index) in missingScopes" :key="index">
            <code>{{ String(scope.action) }}</code> on
            <code>{{ String(scope.resource) }}</code> —
            <span class="muted">{{ String(scope.reason) }}</span>
          </li>
        </ul>
        <p class="note">
          A denied call still produces an audit event (outcome <code>denied</code>) with no
          report and no chain commitment. This idempotency key is now bound to the denied
          request — click <strong>New key</strong> before retrying.
        </p>
      </div>

      <div v-if="result" class="result-block stack">
        <div class="row">
          <StatusPill
            :label="replay ? 'REPLAYED (HTTP 200)' : 'EXECUTED (HTTP 201)'"
            :tone="replay ? 'muted' : 'ok'"
            :title="
              replay
                ? 'Same idempotency key: the stored audit event was returned, nothing was re-executed.'
                : 'A new execution and a new audit event were created.'
            "
          />
          <span class="muted small mono">audit {{ result.data.audit.id }}</span>
        </div>

        <table class="data">
          <tbody>
            <tr>
              <th>Outcome</th>
              <td class="mono">{{ result.data.audit.outcome }}</td>
            </tr>
            <tr>
              <th>Report SHA-256</th>
              <td>
                <span class="hash">{{ result.data.audit.report_sha256 }}</span>
                <p class="muted small">
                  Integrity only: a hash does not prove the report is correct or original.
                </p>
              </td>
            </tr>
            <tr>
              <th>Chain status</th>
              <td>
                <span
                  class="pill"
                  :class="
                    chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).tone
                  "
                >
                  {{ chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).label }}
                </span>
                <span class="muted small">
                  {{ chainStatusBadge(result.data.audit.chain_status, result.data.is_mock).title }}
                </span>
              </td>
            </tr>
            <tr>
              <th>Chain ref</th>
              <td class="mono small">
                {{ result.data.audit.chain_tx_hash ?? 'none' }}
              </td>
            </tr>
            <tr>
              <th>Recorded at</th>
              <td class="mono small">{{ formatUtc(result.data.audit.created_at) }}</td>
            </tr>
          </tbody>
        </table>

        <div>
          <p class="card-title">Report (off-chain)</p>
          <pre class="code">{{ prettyJson(result.data.report) }}</pre>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.grow {
  flex: 1;
  min-width: 180px;
}

.narrow {
  width: 110px;
}

.result-block {
  margin-top: 14px;
  border-top: 1px solid var(--border);
  padding-top: 14px;
}

.error-line {
  margin: 8px 0 4px;
  font-size: 0.85rem;
}

.missing {
  margin: 6px 0;
  padding-left: 18px;
  font-size: 0.78rem;
}
</style>
