<script setup lang="ts">
import { onMounted, ref } from 'vue'

interface Health {
  status: string
  chain_adapter: string
  chain_mode: string
}

interface ApiStatus {
  service: string
  api_version: string
  chain_mode: string
}

const apiBase = (import.meta.env.VITE_API_BASE ?? '').replace(/\/+$/, '')

const health = ref<Health | null>(null)
const api = ref<ApiStatus | null>(null)
const error = ref<string | null>(null)
const apiError = ref<string | null>(null)
const loading = ref(true)

function chainBadge(mode: string | undefined): { label: string; cls: string } {
  if (mode === 'mock') return { label: 'MOCK', cls: 'badge mock' }
  if (mode === 'live') return { label: 'LIVE (read-only)', cls: 'badge live' }
  return { label: 'DISABLED', cls: 'badge disabled' }
}

onMounted(async () => {
  try {
    const [healthRes, apiRes] = await Promise.all([
      fetch(`${apiBase}/health`),
      fetch(`${apiBase}/api/status`),
    ])
    if (!healthRes.ok) throw new Error(`health HTTP ${healthRes.status}`)
    health.value = (await healthRes.json()) as Health
    if (apiRes.ok) {
      api.value = (await apiRes.json()) as ApiStatus
    } else {
      apiError.value = `HTTP ${apiRes.status}`
    }
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : String(cause)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <div class="brand">
        <span class="mark">QT</span>
        <div>
          <h1>QuantTrust</h1>
          <p class="muted">Verifiable identity, scoped permissions and tamper-evident audit trails for AI agents</p>
        </div>
      </div>
      <span class="env-tag">MVP · local</span>
    </header>

    <main class="grid">
      <section class="card">
        <h2>Backend status</h2>
        <p v-if="loading" class="muted">Checking <code>{{ apiBase || '/' }}health</code>…</p>
        <p v-else-if="error" class="danger">Unreachable: {{ error }}</p>
        <ul v-else-if="health" class="kv">
          <li><span>status</span><code>{{ health.status }}</code></li>
          <li><span>chain adapter</span><code>{{ health.chain_adapter }}</code></li>
          <li>
            <span>chain mode</span>
            <span :class="chainBadge(health.chain_mode).cls">{{ chainBadge(health.chain_mode).label }}</span>
          </li>
        </ul>
      </section>

      <section class="card">
        <h2>API</h2>
        <p v-if="loading" class="muted">Checking <code>/api/status</code>…</p>
        <p v-else-if="error" class="danger">Unreachable: {{ error }}</p>
        <p v-else-if="apiError" class="danger">Unreachable: {{ apiError }}</p>
        <ul v-else-if="api" class="kv">
          <li><span>service</span><code>{{ api.service }}</code></li>
          <li><span>version</span><code>{{ api.api_version }}</code></li>
          <li>
            <span>chain mode</span>
            <span :class="chainBadge(api.chain_mode).cls">{{ chainBadge(api.chain_mode).label }}</span>
          </li>
        </ul>
      </section>

      <section class="card">
        <h2>Trust problem</h2>
        <ul class="questions">
          <li>Which agent performed this action?</li>
          <li>Who controls that agent?</li>
          <li>What was it allowed to do?</li>
          <li>Was permission still active at execution time?</li>
          <li>Has the recorded output changed since it was committed?</li>
        </ul>
      </section>

      <section class="card wide">
        <h2>MVP workflow</h2>
        <ol class="flow">
          <li>Register an agent</li>
          <li>Grant scoped permission</li>
          <li>Execute a protected demo task</li>
          <li>Hash the output and create an audit record</li>
          <li>Verify the digest against the audit commitment</li>
          <li>Revoke permission and confirm execution is denied</li>
        </ol>
      </section>
    </main>

    <footer class="foot">
      <span class="muted">Team woodgatea · MetaEarth HARBOR 2026 · AI &amp; Trust Infrastructure</span>
    </footer>
  </div>
</template>

<style scoped>
.shell {
  max-width: 1080px;
  margin: 0 auto;
  padding: 28px 24px 48px;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 20px;
  border-bottom: 1px solid var(--border);
}

.brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.mark {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 10px;
  background: var(--accent-dim);
  color: var(--accent);
  font-family: var(--mono);
  font-weight: 700;
}

h1 {
  margin: 0;
  font-size: 1.25rem;
  letter-spacing: 0.02em;
}

.topbar p {
  margin: 2px 0 0;
  font-size: 0.8rem;
}

.env-tag {
  font-family: var(--mono);
  font-size: 0.72rem;
  padding: 4px 8px;
  border: 1px solid var(--border);
  border-radius: 999px;
  color: var(--muted);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px;
  margin-top: 24px;
}

.card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px 20px;
}

.card.wide {
  grid-column: 1 / -1;
}

h2 {
  margin: 0 0 12px;
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
  font-family: var(--mono);
}

.kv {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
}

.kv li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 8px 10px;
  background: var(--panel-2);
  border-radius: 8px;
  font-size: 0.85rem;
}

.kv code {
  color: var(--accent);
}

.badge {
  font-family: var(--mono);
  font-size: 0.7rem;
  padding: 2px 8px;
  border-radius: 999px;
}

.badge.mock {
  color: var(--warn);
  border: 1px solid var(--warn);
}

.badge.live {
  color: var(--accent);
  border: 1px solid var(--accent);
}

.badge.disabled {
  color: var(--muted);
  border: 1px solid var(--muted);
}

.questions {
  margin: 0;
  padding-left: 18px;
  display: grid;
  gap: 6px;
  font-size: 0.88rem;
  color: var(--text);
}

.flow {
  margin: 0;
  padding: 0;
  list-style: none;
  counter-reset: step;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 8px;
}

.flow li {
  counter-increment: step;
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  background: var(--panel-2);
  border-radius: 8px;
  font-size: 0.85rem;
}

.flow li::before {
  content: counter(step, decimal-leading-zero);
  font-family: var(--mono);
  color: var(--accent);
  font-size: 0.72rem;
}

.muted {
  color: var(--muted);
}

.danger {
  color: var(--danger);
}

.foot {
  margin-top: 32px;
  padding-top: 16px;
  border-top: 1px solid var(--border);
  font-size: 0.75rem;
}
</style>
