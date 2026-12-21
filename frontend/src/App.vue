<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  api,
  ApiError,
  type AgentRead,
  type ApiStatus,
  type AuditRead,
  type Health,
  type PermissionRead,
} from './api'
import AgentPanel from './components/AgentPanel.vue'
import AuditPanel from './components/AuditPanel.vue'
import OverviewPage from './components/OverviewPage.vue'
import PermissionPanel from './components/PermissionPanel.vue'
import StatusBar from './components/StatusBar.vue'
import StatusPill from './components/StatusPill.vue'
import TaskPanel from './components/TaskPanel.vue'
import { chainStatusBadge } from './ui'

type AppView = 'overview' | 'console'

function readViewFromHash(): AppView {
  return window.location.hash === '#console' ? 'console' : 'overview'
}

const activeView = ref<AppView>(readViewFromHash())

function setView(view: AppView) {
  activeView.value = view
  const targetHash = view === 'console' ? '#console' : '#overview'
  if (window.location.hash !== targetHash) {
    window.history.replaceState(null, '', targetHash)
  }
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function onHashChange() {
  activeView.value = readViewFromHash()
}

const REQUIRED_ACTIONS = ['market:read', 'report:create']

/**
 * Legend entries. `emitted` says whether this build can actually produce the
 * status, so the UI never implies a live chain write that does not exist.
 */
const LEGEND = [
  { status: 'mock', emitted: 'produced by the mock adapter' },
  { status: 'offchain', emitted: 'default: database only' },
  { status: 'pending', emitted: 'not produced by this build' },
  {
    status: 'confirmed',
    emitted: 'requires a live adapter with a funded signer and writes enabled',
  },
  { status: 'failed', emitted: 'anchor attempt failed' },
]

const health = ref<Health | null>(null)
const apiStatus = ref<ApiStatus | null>(null)
const booting = ref(true)
const bootError = ref<string | null>(null)

const agents = ref<AgentRead[]>([])
const agentsLoading = ref(true)
const agentsError = ref<string | null>(null)

const selectedId = ref<string | null>(null)
const permissions = ref<PermissionRead[]>([])
const permissionsLoading = ref(false)
const permissionsError = ref<string | null>(null)

const audits = ref<AuditRead[]>([])
const auditsLoading = ref(false)
const auditsError = ref<string | null>(null)
const digestVerified = ref(false)

function toMessage(cause: unknown): string {
  if (cause instanceof ApiError) return cause.message
  return cause instanceof Error ? cause.message : String(cause)
}

const selectedAgent = computed(
  () => agents.value.find((agent) => agent.id === selectedId.value) ?? null,
)

const activeActions = computed(() =>
  permissions.value
    .filter(
      (permission) =>
        !permission.revoked_at &&
        (!permission.expires_at || Date.parse(permission.expires_at) > Date.now()),
    )
    .map((permission) => permission.action),
)

const hasSuccessAudit = computed(() => audits.value.some((audit) => audit.outcome === 'success'))
const hasDeniedAudit = computed(() => audits.value.some((audit) => audit.outcome === 'denied'))

interface Step {
  label: string
  done: boolean
  hint?: string
}

const steps = computed<Step[]>(() => {
  const agentReady = agents.value.length > 0
  const scoped = REQUIRED_ACTIONS.every((action) => activeActions.value.includes(action))
  return [
    { label: 'Register agent', done: agentReady },
    { label: 'Grant scoped permission', done: scoped },
    { label: 'Execute protected task', done: hasSuccessAudit.value },
    { label: 'Verify digest', done: digestVerified.value, hint: 'Inspect an audit → Verify' },
    { label: 'Revoke and confirm denial', done: hasDeniedAudit.value },
  ]
})

async function loadAgents() {
  agentsLoading.value = true
  agentsError.value = null
  try {
    agents.value = await api.listAgents()
    if (selectedId.value && !agents.value.some((agent) => agent.id === selectedId.value)) {
      selectedId.value = null
    }
    if (!selectedId.value && agents.value.length > 0) {
      planSelect(agents.value[0]!.id)
    }
  } catch (cause) {
    agentsError.value = toMessage(cause)
  } finally {
    agentsLoading.value = false
  }
}

async function loadPermissions(agentId: string) {
  permissionsLoading.value = true
  permissionsError.value = null
  try {
    permissions.value = await api.listPermissions(agentId)
  } catch (cause) {
    permissions.value = []
    permissionsError.value = toMessage(cause)
  } finally {
    permissionsLoading.value = false
  }
}

async function loadAudits(agentId: string) {
  auditsLoading.value = true
  auditsError.value = null
  try {
    audits.value = await api.listAudits(agentId)
  } catch (cause) {
    audits.value = []
    auditsError.value = toMessage(cause)
  } finally {
    auditsLoading.value = false
  }
}

function planSelect(agentId: string) {
  selectedId.value = agentId
  // Verification state belongs to one agent's trail; never carry it across.
  digestVerified.value = false
  void loadPermissions(agentId)
  void loadAudits(agentId)
}

function selectAgent(agentId: string) {
  if (agentId === selectedId.value) return
  planSelect(agentId)
}

async function refreshSelected() {
  if (!selectedId.value) return
  await Promise.all([loadPermissions(selectedId.value), loadAudits(selectedId.value)])
}

async function onAgentCreated(agentId: string) {
  await loadAgents()
  planSelect(agentId)
}

async function onAgentChanged() {
  await loadAgents()
  await refreshSelected()
}

onMounted(async () => {
  window.addEventListener('hashchange', onHashChange)
  try {
    const [healthResult, statusResult] = await Promise.allSettled([api.health(), api.status()])
    if (healthResult.status === 'fulfilled') health.value = healthResult.value
    if (statusResult.status === 'fulfilled') apiStatus.value = statusResult.value
    if (healthResult.status === 'rejected') throw healthResult.reason
    await loadAgents()
  } catch (cause) {
    bootError.value = toMessage(cause)
    agentsLoading.value = false
  } finally {
    booting.value = false
  }
})

onUnmounted(() => {
  window.removeEventListener('hashchange', onHashChange)
})
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <button class="brand brand-btn" type="button" @click="setView('overview')">
        <span class="mark">QT</span>
        <div>
          <h1>QuantTrust</h1>
          <p class="muted small">
            Verifiable agent identity, owner-granted scope and tamper-evident audit trails
          </p>
        </div>
      </button>
      <div class="topbar-right">
        <nav class="view-switch" aria-label="Workspace view">
          <button
            type="button"
            class="switch-btn"
            :class="{ active: activeView === 'overview' }"
            @click="setView('overview')"
          >
            Overview
          </button>
          <button
            type="button"
            class="switch-btn"
            :class="{ active: activeView === 'console' }"
            @click="setView('console')"
          >
            Live Console
          </button>
        </nav>
        <StatusBar
          :health="health"
          :status="apiStatus"
          :error="bootError"
          :loading="booting"
        />
        <span class="env-tag">MVP · local</span>
      </div>
    </header>

    <OverviewPage
      v-if="activeView === 'overview'"
      :health="health"
      :status="apiStatus"
      :error="bootError"
      :loading="booting"
      :agent-count="agents.length"
      @enter-console="setView('console')"
    />

    <template v-else>
      <div v-if="bootError" class="banner error boot">
        Backend unreachable — {{ bootError }}. Start it with
        <code>cd backend &amp;&amp; uv run uvicorn app.main:app --reload</code>.
      </div>

      <ol class="steps">
        <li v-for="step in steps" :key="step.label" :class="{ done: step.done }">
          <span class="dot" />
          <span class="step-label">{{ step.label }}</span>
          <span v-if="step.hint" class="muted small hint">{{ step.hint }}</span>
        </li>
      </ol>

      <main class="layout">
        <AgentPanel
          class="agents"
          :agents="agents"
          :selected-id="selectedId"
          :loading="agentsLoading"
          :error="agentsError"
          @select="selectAgent"
          @created="onAgentCreated"
          @refresh="loadAgents"
          @changed="onAgentChanged"
        />

        <div class="right-col">
          <PermissionPanel
            :agent="selectedAgent"
            :permissions="permissions"
            :loading="permissionsLoading"
            :error="permissionsError"
            @changed="onAgentChanged"
          />
          <TaskPanel
            :agent="selectedAgent"
            :permissions="permissions"
            @executed="refreshSelected"
          />
        </div>

        <AuditPanel
          class="audits"
          :agent="selectedAgent"
          :audits="audits"
          :loading="auditsLoading"
          :error="auditsError"
          @refresh="refreshSelected"
          @verified="(ok) => { digestVerified = ok }"
        />

        <section class="card legend">
          <div class="card-header">
            <h2 class="card-title">What the labels mean</h2>
          </div>
          <ul class="legend-list">
            <li v-for="entry in LEGEND" :key="entry.status">
              <StatusPill
                :label="chainStatusBadge(entry.status).label"
                :tone="chainStatusBadge(entry.status).tone"
              />
              <span class="muted small">{{ chainStatusBadge(entry.status).title }}</span>
              <span class="legend-flag small">{{ entry.emitted }}</span>
            </li>
          </ul>
          <p class="note">
            Identity and permission state stay off-chain in this MVP; only an audit digest is meant
            to be committed on ME Network. This build records <code>MOCK</code> anchors by default;
            <code>CONFIRMED</code> appears only after a real transaction is mined and read back from
            the contract. No explorer link is shown because the testnet explorer URL template is
            unverified. A hash proves integrity against a known digest; it does not prove authorship,
            correctness or originality.
          </p>
        </section>
      </main>
    </template>

    <footer class="foot muted small">
      Team woodgatea · MetaEarth HARBOR 2026 · AI &amp; Trust Infrastructure
    </footer>
  </div>
</template>

<style scoped>
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-btn {
  background: transparent;
  border: none;
  padding: 0;
  text-align: left;
  color: inherit;
}

.brand-btn:hover:not(:disabled) {
  background: transparent;
  border-color: transparent;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.view-switch {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--panel-2);
}

.switch-btn {
  border: 1px solid transparent;
  background: transparent;
  color: var(--muted);
  font-size: 0.76rem;
  padding: 5px 11px;
  border-radius: 7px;
}

.switch-btn:hover:not(:disabled) {
  background: rgba(77, 208, 167, 0.08);
  border-color: transparent;
  color: var(--text);
}

.switch-btn.active {
  background: var(--accent-dim);
  border-color: var(--accent-dim);
  color: #eafff6;
  font-weight: 600;
}

.mark {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 10px;
  background: var(--accent-dim);
  color: var(--accent);
  font-family: var(--mono);
  font-weight: 700;
}

h1 {
  margin: 0;
  font-size: 1.15rem;
  letter-spacing: 0.02em;
}

.brand p {
  margin: 2px 0 0;
}

.env-tag {
  font-family: var(--mono);
  font-size: 0.7rem;
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  color: var(--muted);
}

.boot {
  margin-top: 14px;
}

.steps {
  list-style: none;
  margin: 16px 0 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.steps li {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border: 1px solid var(--border);
  border-radius: 999px;
  font-size: 0.78rem;
  color: var(--muted);
  background: var(--panel-2);
}

.steps li.done {
  color: var(--text);
  border-color: var(--accent-dim);
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--border-strong);
}

.steps li.done .dot {
  background: var(--accent);
}

.hint {
  font-family: var(--mono);
  font-size: 0.66rem;
}

.layout {
  display: grid;
  gap: 16px;
  margin-top: 16px;
  grid-template-columns: minmax(0, 360px) minmax(0, 1fr);
  align-items: start;
}

.right-col {
  display: grid;
  gap: 16px;
  min-width: 0;
}

.audits,
.legend {
  grid-column: 1 / -1;
}

.legend-list {
  list-style: none;
  margin: 0 0 12px;
  padding: 0;
  display: grid;
  gap: 8px;
}

.legend-list li {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.legend-flag {
  font-family: var(--mono);
  color: var(--muted);
  border-left: 1px solid var(--border-strong);
  padding-left: 8px;
}

.foot {
  margin-top: 28px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

@media (max-width: 900px) {
  .layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
