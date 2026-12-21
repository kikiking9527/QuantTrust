<script setup lang="ts">
import { ref } from 'vue'
import { api, ApiError, type AgentRead } from '../api'
import { formatUtc } from '../ui'
import StatusPill from './StatusPill.vue'

const props = defineProps<{
  agents: AgentRead[]
  selectedId: string | null
  loading: boolean
  error: string | null
}>()

const emit = defineEmits<{
  select: [agentId: string]
  created: [agentId: string]
  refresh: []
  changed: []
}>()

const name = ref('Demo Research Agent')
const description = ref('Read-only public market snapshot agent used for the QuantTrust demo.')
const version = ref('0.1.0')
const capabilities = ref('market:read, report:create')
const submitting = ref(false)
const formError = ref<string | null>(null)

async function submit() {
  formError.value = null
  const trimmedName = name.value.trim()
  if (!trimmedName) {
    formError.value = 'Name is required.'
    return
  }
  submitting.value = true
  try {
    const agent = await api.createAgent({
      name: trimmedName,
      description: description.value.trim(),
      version: version.value.trim() || '0.1.0',
      capabilities: capabilities.value
        .split(',')
        .map((item) => item.trim())
        .filter((item) => item.length > 0),
    })
    emit('created', agent.id)
  } catch (cause) {
    formError.value = cause instanceof ApiError ? cause.message : String(cause)
  } finally {
    submitting.value = false
  }
}

async function disable(agentId: string) {
  formError.value = null
  // Disabling is one-way in this MVP (there is no re-enable endpoint), so ask
  // first instead of destroying the demo agent on a misclick.
  const target = props.agents.find((agent) => agent.id === agentId)
  const label = target ? target.name : agentId
  if (!window.confirm(`Disable "${label}"? This cannot be undone in this build.`)) return
  try {
    await api.disableAgent(agentId)
    emit('changed')
  } catch (cause) {
    formError.value = cause instanceof ApiError ? cause.message : String(cause)
  }
}
</script>

<template>
  <section class="card">
    <div class="card-header">
      <h2 class="card-title">Agents · {{ props.agents.length }}</h2>
      <button class="tiny ghost" :disabled="loading" @click="emit('refresh')">Refresh</button>
    </div>

    <div v-if="loading" class="empty">Loading agents…</div>
    <div v-else-if="error" class="banner error">{{ error }}</div>
    <div v-else-if="props.agents.length === 0" class="empty">
      No agents yet. Register one below to start the workflow.
    </div>

    <ul v-else class="agent-list">
      <li
        v-for="agent in props.agents"
        :key="agent.id"
        class="agent"
        :class="{ selected: agent.id === props.selectedId }"
      >
        <button class="agent-hit" @click="emit('select', agent.id)">
          <span class="agent-main">
            <strong>{{ agent.name }}</strong>
            <StatusPill
              :label="agent.status === 'active' ? 'ACTIVE' : 'DISABLED'"
              :tone="agent.status === 'active' ? 'ok' : 'muted'"
            />
          </span>
          <span class="muted small mono">v{{ agent.version }} · {{ formatUtc(agent.created_at) }}</span>
          <span class="muted small mono id">{{ agent.id }}</span>
        </button>
        <button
          v-if="agent.status === 'active'"
          class="tiny danger"
          :title="'Disable ' + agent.name"
          @click="disable(agent.id)"
        >
          Disable
        </button>
      </li>
    </ul>

    <form class="stack create" @submit.prevent="submit">
      <p class="card-title">Register agent</p>
      <label class="field">
        <span>Name</span>
        <input v-model="name" type="text" maxlength="200" placeholder="Agent name" />
      </label>
      <div class="row field-row">
        <label class="field version-field">
          <span>Version</span>
          <input v-model="version" type="text" maxlength="64" />
        </label>
        <label class="field capabilities-field">
          <span>Capabilities (comma separated)</span>
          <input v-model="capabilities" type="text" placeholder="market:read, report:create" />
        </label>
      </div>
      <label class="field">
        <span>Description</span>
        <textarea v-model="description" rows="2" maxlength="10000" />
      </label>
      <div class="spread">
        <button class="primary" type="submit" :disabled="submitting">
          {{ submitting ? 'Registering…' : 'Register agent' }}
        </button>
        <span class="muted small">Owner is bound server-side; the client cannot set it.</span>
      </div>
      <div v-if="formError" class="banner error">{{ formError }}</div>
    </form>
  </section>
</template>

<style scoped>
.agent-list {
  list-style: none;
  margin: 0 0 14px;
  padding: 0;
  display: grid;
  gap: 6px;
}

.agent {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 6px 4px 0;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--panel-2);
}

.agent.selected {
  border-color: var(--accent-dim);
  background: #10201c;
}

.agent-hit {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 2px;
  text-align: left;
  background: transparent;
  border: none;
  padding: 8px 10px;
}

.agent-hit:hover:not(:disabled) {
  background: transparent;
  border-color: transparent;
}

.agent-main {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.88rem;
}

.id {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.create {
  border-top: 1px solid var(--border);
  padding-top: 12px;
}

.field-row {
  align-items: flex-end;
}

.version-field {
  flex: 0 0 88px;
}

.capabilities-field {
  flex: 1 1 210px;
  min-width: 0;
}
</style>
