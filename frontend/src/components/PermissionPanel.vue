<script setup lang="ts">
import { ref, watch } from 'vue'
import { api, ApiError, type AgentRead, type PermissionRead } from '../api'
import { formatUtc, permissionBadge, permissionState } from '../ui'
import StatusPill from './StatusPill.vue'

const props = defineProps<{
  agent: AgentRead | null
  permissions: PermissionRead[]
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{ changed: [] }>()

const action = ref('market:read')
const resource = ref('QQQ')
const expiryMinutes = ref<number | null>(null)
const submitting = ref(false)
const formError = ref<string | null>(null)
const busyId = ref<string | null>(null)

watch(
  () => props.agent?.id,
  () => {
    formError.value = null
    expiryMinutes.value = null
  },
)

async function grant() {
  if (!props.agent) return
  formError.value = null
  const trimmedAction = action.value.trim()
  const trimmedResource = resource.value.trim()
  if (!trimmedAction || !trimmedResource) {
    formError.value = 'Action and resource are required.'
    return
  }
  let expiresAt: string | null = null
  if (expiryMinutes.value !== null) {
    if (!Number.isFinite(expiryMinutes.value) || expiryMinutes.value <= 0) {
      formError.value = 'Expiry must be a positive number of minutes.'
      return
    }
    expiresAt = new Date(Date.now() + expiryMinutes.value * 60_000).toISOString()
  }
  submitting.value = true
  try {
    await api.grantPermission(props.agent.id, {
      action: trimmedAction,
      resource: trimmedResource,
      expires_at: expiresAt,
    })
    emit('changed')
  } catch (cause) {
    formError.value = cause instanceof ApiError ? cause.message : String(cause)
  } finally {
    submitting.value = false
  }
}

async function revoke(permissionId: string) {
  formError.value = null
  busyId.value = permissionId
  try {
    await api.revokePermission(permissionId)
    emit('changed')
  } catch (cause) {
    formError.value = cause instanceof ApiError ? cause.message : String(cause)
  } finally {
    busyId.value = null
  }
}
</script>

<template>
  <section class="card">
    <div class="card-header">
      <h2 class="card-title">Scoped permissions</h2>
      <StatusPill
        v-if="props.agent"
        :label="props.agent.status === 'active' ? 'AGENT ACTIVE' : 'AGENT DISABLED'"
        :tone="props.agent.status === 'active' ? 'ok' : 'muted'"
      />
    </div>

    <p v-if="!props.agent" class="empty">Select or register an agent to manage permissions.</p>

    <template v-else>
      <div v-if="props.loading" class="empty">Loading permissions…</div>
      <div v-else-if="props.error" class="banner error">{{ props.error }}</div>
      <div v-else-if="props.permissions.length === 0" class="empty">
        No permissions granted. Every protected task call is denied until the owner grants scope.
      </div>
      <table v-else class="data">
        <thead>
          <tr>
            <th>Action</th>
            <th>Resource</th>
            <th>State</th>
            <th>Expires</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="permission in props.permissions" :key="permission.id">
            <td class="mono">{{ permission.action }}</td>
            <td class="mono">{{ permission.resource }}</td>
            <td>
              <StatusPill
                :label="permissionBadge(permissionState(permission)).label"
                :tone="permissionBadge(permissionState(permission)).tone"
                :title="permissionBadge(permissionState(permission)).title"
              />
            </td>
            <td class="muted small">{{ formatUtc(permission.expires_at) }}</td>
            <td class="right">
              <button
                v-if="permissionState(permission) === 'active'"
                class="tiny danger"
                :disabled="busyId === permission.id"
                @click="revoke(permission.id)"
              >
                {{ busyId === permission.id ? 'Revoking…' : 'Revoke' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>

      <form class="stack grant" @submit.prevent="grant">
        <p class="card-title">Grant permission</p>
        <div class="row">
          <label class="field grow">
            <span>Action</span>
            <!-- Fixed to the scopes the demo task actually requires: a free-text
                 field let typos create meaningless scopes. -->
            <select v-model="action">
              <option value="market:read">market:read</option>
              <option value="report:create">report:create</option>
            </select>
          </label>
          <label class="field grow">
            <span>Resource</span>
            <input v-model="resource" type="text" maxlength="200" />
          </label>
          <label class="field narrow">
            <span>Expires in (min)</span>
            <input v-model.number="expiryMinutes" type="number" min="1" placeholder="never" />
          </label>
        </div>
        <div class="spread">
          <button class="primary" type="submit" :disabled="submitting">
            {{ submitting ? 'Granting…' : 'Grant permission' }}
          </button>
          <span class="muted small">
            The demo task needs <code>market:read</code> and <code>report:create</code> on
            <code>QQQ</code>.
          </span>
        </div>
        <div v-if="formError" class="banner error">{{ formError }}</div>
      </form>

      <p class="note">
        The backend re-evaluates every scope on each protected call. Revoking a permission here
        cannot be bypassed by the client, and an agent can never grant itself scope.
      </p>
    </template>
  </section>
</template>

<style scoped>
.grant {
  border-top: 1px solid var(--border);
  padding-top: 12px;
  margin-top: 12px;
}

.grow {
  flex: 1;
  min-width: 130px;
}

.narrow {
  width: 130px;
}

.right {
  text-align: right;
}
</style>
