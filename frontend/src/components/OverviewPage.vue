<script setup lang="ts">
import { computed, ref } from 'vue'
import type { ApiStatus, Health } from '../api'
import { chainModeBadge } from '../ui'
import StatusPill from './StatusPill.vue'

const props = defineProps<{
  health: Health | null
  status: ApiStatus | null
  error: string | null
  loading: boolean
  agentCount: number
}>()

const emit = defineEmits<{ enterConsole: [] }>()

type ScenarioId = 'anchor' | 'revoke' | 'verify'

interface Scenario {
  id: ScenarioId
  tab: string
  badge: string
  badgeTone: 'ok' | 'danger' | 'accent'
  title: string
  summary: string
  endpoint: string
  decision: string
  fields: Array<{ label: string; value: string; mono?: boolean }>
  footnote: string
}

const SCENARIOS: Scenario[] = [
  {
    id: 'anchor',
    tab: '01 · Allow & Anchor',
    badge: 'CONFIRMED · ME TESTNET',
    badgeTone: 'ok',
    title: 'Authorized execution anchored on ME Hub EVM',
    summary:
      'Owner grants market:read and report:create on QQQ. Backend validates both scopes, runs the deterministic research agent, hashes canonical JSON, and commits only the 32-byte digest on-chain.',
    endpoint: 'POST /api/agents/{id}/tasks → HTTP 201',
    decision: 'ALLOWED · 2/2 scopes verified server-side',
    fields: [
      { label: 'Report SHA-256', value: 'd60ecea8d92d44b21d3e10fade8a73a69e9cf7ae152683f45b044a0078cea49c', mono: true },
      { label: 'ME Testnet Tx', value: '0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7', mono: true },
      { label: 'Block / Gas', value: '5,860,990 · 116,239 gas (Chain ID 400)', mono: true },
    ],
    footnote: 'Real testnet transaction recorded 2026-12-15; full report stays off-chain.',
  },
  {
    id: 'revoke',
    tab: '02 · Revoke & Deny',
    badge: 'DENIED · OFF-CHAIN',
    badgeTone: 'danger',
    title: 'Immediate server-side enforcement after revocation',
    summary:
      'Owner revokes report:create. Retrying the protected task is rejected immediately by the FastAPI policy engine. No report is generated and no chain commitment is written, while the denial itself is audited.',
    endpoint: 'POST /api/agents/{id}/tasks → HTTP 403',
    decision: 'DENIED · missing_permission (report:create on QQQ)',
    fields: [
      { label: 'Policy rule', value: 'Deny by default — UI cannot bypass backend authorization' },
      { label: 'Audit outcome', value: 'denied · report_sha256: null · chain_status: offchain', mono: true },
      { label: 'Owner safety', value: 'Owner bound server-side; agent cannot grant or alter scope' },
    ],
    footnote: 'Every negative case (missing, expired, revoked, scope mismatch, disabled) is tested.',
  },
  {
    id: 'verify',
    tab: '03 · Readback Verify',
    badge: 'INDEPENDENT READBACK',
    badgeTone: 'accent',
    title: 'Third-party verification without trusting the app',
    summary:
      'Verification recomputes SHA-256 from the stored canonical JSON and compares it against getAudit(auditKey) read directly from QuantTrustAuditAnchor on ME Network.',
    endpoint: 'POST /api/audit/{id}/verify + Foundry cast call',
    decision: 'MATCH · recomputed digest === on-chain commitment',
    fields: [
      { label: 'Contract', value: '0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78', mono: true },
      { label: 'auditKey', value: '0x91ffa2d06794636cb76d9267bec365a48a13c67ef5a5d69d41771f045d98812e', mono: true },
      { label: 'Readback gate', value: 'Never marked confirmed from tx hash alone; requires matching readback' },
    ],
    footnote: 'A digest proves integrity against a known commitment, not truth or authorship.',
  },
]

const activeScenarioId = ref<ScenarioId>('anchor')
const activeScenario = computed(
  () => SCENARIOS.find((item) => item.id === activeScenarioId.value) ?? SCENARIOS[0]!,
)

const PROOF_METRICS = [
  {
    value: '141',
    unit: 'tests',
    label: 'Backend pytest suite passing',
    detail: 'Identity, deny-by-default permissions, canonical hashing, and local Anvil EVM write/readback',
  },
  {
    value: '22',
    unit: 'tests',
    label: 'Foundry contract tests passing',
    detail: 'Writer-only anchoring, owner-rotatable writer, duplicate idempotency, conflict revert',
  },
  {
    value: '400',
    unit: 'EVM ID',
    label: 'ME Hub Beta Testnet verified',
    detail: 'Live contract deployed at block 5,860,977 and audit digest anchored at block 5,860,990',
  },
  {
    value: '0',
    unit: 'bytes PII',
    label: 'Private reports placed on-chain',
    detail: 'Prompts and full reports stay off-chain; only 32-byte SHA-256 digests and keys go on-chain',
  },
]

const PILLARS = [
  {
    index: '01',
    title: 'Verifiable Agent Identity',
    subtitle: 'Server-bound ownership',
    body: 'Every agent is registered with stable metadata, version, capabilities, and active/disabled lifecycle. Ownership is bound on the server—never accepted from client or agent payloads—so an agent cannot spoof or reassign its owner.',
    tag: 'IdentityService · SQLite MVP',
  },
  {
    index: '02',
    title: 'Deny-by-Default Permissions',
    subtitle: 'Least-privilege scope gate',
    body: 'Owners grant explicit action/resource pairs (such as market:read and report:create on QQQ) with optional expiry. Every protected task is re-evaluated server-side before execution; revoking a scope takes effect immediately.',
    tag: 'PermissionService · Fail-closed',
  },
  {
    index: '03',
    title: 'ME Network Audit Anchoring',
    subtitle: 'Receipt + contract readback',
    body: 'Reports are canonically serialized and hashed with SHA-256. The digest and deterministic keys are anchored to QuantTrustAuditAnchor on ME Network. A record is marked CONFIRMED only after a mined receipt and matching on-chain readback.',
    tag: 'QuantTrustAuditAnchor.sol · solc 0.8.24',
  },
]

const WORKFLOW_STEPS = [
  {
    num: '01',
    title: 'Register Agent',
    desc: 'Create an agent identity with declared capabilities and server-bound owner.',
  },
  {
    num: '02',
    title: 'Grant Scopes',
    desc: 'Explicitly authorize market:read and report:create for resource QQQ.',
  },
  {
    num: '03',
    title: 'Execute & Hash',
    desc: 'Run the deterministic task, canonicalize output JSON, and compute SHA-256.',
  },
  {
    num: '04',
    title: 'Anchor & Verify',
    desc: 'Commit digest to ME Network, read back from contract, and verify integrity.',
  },
  {
    num: '05',
    title: 'Revoke & Deny',
    desc: 'Revoke report:create and confirm the backend blocks execution and logs denial.',
  },
]

const EVIDENCE_ROWS = [
  { label: 'ME Testnet EVM RPC', value: 'https://beta-hub-8545.explorer-testnet.me' },
  { label: 'EVM Chain ID', value: '400 (0x190) · Cosmos Hub ID: mechain_400-1' },
  { label: 'Audit-Anchor Contract', value: '0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78' },
  { label: 'Deployment Tx (Block 5,860,977)', value: '0x09435aa045c571629b992860db1a4696c3358f8c707aa7eb1da031940639dc7f' },
  { label: 'Anchored Audit Tx (Block 5,860,990)', value: '0xf5ec0e30bb5f564ba58a3fd259795920d5516822585b23a23a5a188bff6c32d7' },
  { label: 'Anchored Report SHA-256', value: 'd60ecea8d92d44b21d3e10fade8a73a69e9cf7ae152683f45b044a0078cea49c' },
]

const CAST_VERIFY_CMD = `cast call 0xeA9A5a50Ded88a110c0b12d6E6c8B161994c6E78 \\
  "getAudit(bytes32)(bytes32,bytes32,uint64)" \\
  0x91ffa2d06794636cb76d9267bec365a48a13c67ef5a5d69d41771f045d98812e \\
  --rpc-url https://beta-hub-8545.explorer-testnet.me`

const copiedKey = ref<string | null>(null)

async function copyText(key: string, text: string) {
  try {
    await navigator.clipboard.writeText(text)
    copiedKey.value = key
    window.setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = null
    }, 1800)
  } catch {
    copiedKey.value = null
  }
}

function scrollToSection(id: string) {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
</script>

<template>
  <div class="overview">
    <section class="hero">
      <div class="hero-glow" aria-hidden="true" />
      <div class="hero-grid">
        <div class="hero-copy">
          <div class="kicker">
            <span class="kicker-dot" />
            <span>MetaEarth HARBOR 2026 · AI &amp; Trust Infrastructure · Team woodgatea</span>
          </div>
          <h2 class="hero-title">
            Verifiable Trust Layer<br />
            <span class="accent-text">for Autonomous AI Agents</span>
          </h2>
          <p class="hero-lede">
            When an AI agent acts on your behalf, three questions matter:
            <strong>which agent acted</strong>, <strong>whether the action was authorized</strong>,
            and <strong>whether the recorded output changed</strong>. QuantTrust enforces
            deny-by-default permissions on the backend and anchors tamper-evident SHA-256 audit
            digests on ME Network.
          </p>
          <div class="hero-actions">
            <button class="primary btn-lg" @click="emit('enterConsole')">
              Enter Live Console
              <span aria-hidden="true">→</span>
            </button>
            <button class="ghost btn-lg" @click="scrollToSection('me-evidence')">
              Inspect ME Testnet Proof
            </button>
            <button class="text-link" @click="scrollToSection('workflow')">
              See 5-step workflow
            </button>
          </div>
          <div class="hero-live-note">
            <template v-if="loading">
              <StatusPill label="CHECKING BACKEND…" tone="muted" />
            </template>
            <template v-else-if="error">
              <StatusPill label="BACKEND OFFLINE" tone="danger" :title="error" />
              <span class="muted small">Start the FastAPI backend to run interactive tasks in the console.</span>
            </template>
            <template v-else-if="health">
              <StatusPill
                :label="chainModeBadge(health.chain_mode).label"
                :tone="chainModeBadge(health.chain_mode).tone"
              />
              <span class="muted small">
                Local server connected ({{ health.chain_adapter }} · api {{ status?.api_version ?? '0.1' }} ·
                {{ agentCount }} registered {{ agentCount === 1 ? 'agent' : 'agents' }})
              </span>
            </template>
          </div>
        </div>

        <aside class="stage-card" aria-label="Interactive trust lifecycle preview">
          <div class="stage-head">
            <span class="mono small muted">TRUST LIFECYCLE · REAL OBSERVED OUTPUTS</span>
            <StatusPill :label="activeScenario.badge" :tone="activeScenario.badgeTone" />
          </div>

          <div class="stage-tabs" role="tablist">
            <button
              v-for="item in SCENARIOS"
              :key="item.id"
              role="tab"
              :aria-selected="activeScenarioId === item.id"
              class="stage-tab"
              :class="{ active: activeScenarioId === item.id }"
              @click="activeScenarioId = item.id"
            >
              {{ item.tab }}
            </button>
          </div>

          <div class="stage-body">
            <h3>{{ activeScenario.title }}</h3>
            <p class="muted small">{{ activeScenario.summary }}</p>

            <div class="stage-call">
              <code class="endpoint">{{ activeScenario.endpoint }}</code>
              <span class="decision mono">{{ activeScenario.decision }}</span>
            </div>

            <dl class="stage-fields">
              <div v-for="field in activeScenario.fields" :key="field.label" class="stage-field">
                <dt>{{ field.label }}</dt>
                <dd :class="{ 'mono hash-inline': field.mono }">{{ field.value }}</dd>
              </div>
            </dl>
          </div>

          <div class="stage-foot">
            <span class="muted small">{{ activeScenario.footnote }}</span>
            <button class="tiny primary" @click="emit('enterConsole')">Try it live →</button>
          </div>
        </aside>
      </div>

      <div class="metrics-strip">
        <article v-for="metric in PROOF_METRICS" :key="metric.label" class="metric-card">
          <div class="metric-value">
            <strong>{{ metric.value }}</strong>
            <span class="mono">{{ metric.unit }}</span>
          </div>
          <h3>{{ metric.label }}</h3>
          <p class="muted small">{{ metric.detail }}</p>
        </article>
      </div>
    </section>

    <section class="section" id="architecture">
      <div class="section-head">
        <span class="section-kicker mono">CORE ARCHITECTURE</span>
        <h2>Three guarantees, enforced across clear trust boundaries</h2>
        <p class="muted">
          The browser and agent runtime are treated as untrusted with respect to permissions. Policy
          enforcement lives on the FastAPI backend, full reports remain off-chain in SQLite, and
          minimal cryptographic commitments anchor to ME Hub EVM.
        </p>
      </div>

      <div class="pillars-grid">
        <article v-for="pillar in PILLARS" :key="pillar.index" class="pillar-card">
          <div class="pillar-top">
            <span class="pillar-index mono">{{ pillar.index }}</span>
            <span class="pillar-tag mono">{{ pillar.tag }}</span>
          </div>
          <h3>{{ pillar.title }}</h3>
          <p class="pillar-sub">{{ pillar.subtitle }}</p>
          <p class="muted small pillar-body">{{ pillar.body }}</p>
        </article>
      </div>
    </section>

    <section class="section" id="workflow">
      <div class="section-head">
        <span class="section-kicker mono">INTERACTIVE DEMO FLOW</span>
        <h2>Five steps from agent registration to revocation enforcement</h2>
        <p class="muted">
          Walk through the full authorization and verification lifecycle in under five minutes
          directly inside the QuantTrust developer console.
        </p>
      </div>

      <ol class="workflow-grid">
        <li v-for="step in WORKFLOW_STEPS" :key="step.num" class="workflow-card">
          <span class="workflow-num mono">{{ step.num }}</span>
          <h3>{{ step.title }}</h3>
          <p class="muted small">{{ step.desc }}</p>
        </li>
      </ol>
    </section>

    <section class="section" id="me-evidence">
      <div class="section-head">
        <span class="section-kicker mono">ME NETWORK INTEGRATION EVIDENCE</span>
        <h2>Real testnet deployment and independently readable audit anchor</h2>
        <p class="muted">
          Deployed directly on the ME Hub Beta Testnet EVM (no RollApp required when a core feature
          runs on ME Hub). Every identifier below was observed from live chain receipts and
          verified by independent readback—never mocked or fabricated.
        </p>
      </div>

      <div class="evidence-grid">
        <div class="card evidence-table-card">
          <div class="card-header">
            <h3 class="card-title">Recorded ME Testnet Commitments</h3>
            <StatusPill label="ON-CHAIN · TESTNET" tone="ok" />
          </div>
          <dl class="evidence-list">
            <div v-for="row in EVIDENCE_ROWS" :key="row.label" class="evidence-row">
              <dt>{{ row.label }}</dt>
              <dd>
                <span class="hash">{{ row.value }}</span>
                <button
                  class="tiny ghost copy-btn"
                  :title="'Copy ' + row.label"
                  @click="copyText(row.label, row.value)"
                >
                  {{ copiedKey === row.label ? 'Copied' : 'Copy' }}
                </button>
              </dd>
            </div>
          </dl>
        </div>

        <div class="card verify-card">
          <div class="card-header">
            <h3 class="card-title">Verify Outside the App (Foundry)</h3>
            <button class="tiny ghost" @click="copyText('cast', CAST_VERIFY_CMD)">
              {{ copiedKey === 'cast' ? 'Copied command' : 'Copy command' }}
            </button>
          </div>
          <p class="muted small">
            Anyone with the deterministic <code>auditKey</code> can query the contract directly on
            ME Testnet and compare the returned digest against the canonical report SHA-256:
          </p>
          <pre class="code">{{ CAST_VERIFY_CMD }}</pre>
          <div class="note honest-note">
            <strong>Honest evidence boundaries:</strong>
            <ul>
              <li>Testnet only (no mainnet deployment); ME testnet may reset periodically.</li>
              <li>Explorer links are intentionally omitted because the testnet tx URL template is unconfirmed.</li>
              <li>A hash proves integrity against a known digest—not truth, authorship, or timestamp honesty.</li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <section class="closing-cta">
      <div class="closing-copy">
        <span class="section-kicker mono">LIVE DEVELOPER CONSOLE</span>
        <h2>Ready to inspect the live authorization &amp; audit workflow?</h2>
        <p class="muted">
          Register an agent, grant narrow scopes, run the deterministic QQQ research task, verify
          the SHA-256 digest, and test server-side denial after revocation.
        </p>
      </div>
      <div class="closing-actions">
        <button class="primary btn-lg" @click="emit('enterConsole')">
          Launch QuantTrust Console
          <span aria-hidden="true">→</span>
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.overview {
  display: grid;
  gap: 44px;
  margin-top: 20px;
}

/* ------------------------------------------------------------------- hero */

.hero {
  position: relative;
  display: grid;
  gap: 24px;
}

.hero-glow {
  position: absolute;
  inset: -40px -20px auto;
  height: 360px;
  pointer-events: none;
  background:
    radial-gradient(560px 260px at 18% 20%, rgba(77, 208, 167, 0.12), transparent 70%),
    radial-gradient(500px 260px at 84% 15%, rgba(77, 166, 208, 0.08), transparent 70%);
  z-index: 0;
}

.hero-grid {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: 24px;
  align-items: start;
}

.hero-copy {
  display: grid;
  gap: 16px;
  padding-top: 6px;
}

.kicker {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  width: fit-content;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: rgba(17, 24, 33, 0.85);
  font-family: var(--mono);
  font-size: 0.7rem;
  color: var(--muted);
}

.kicker-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 8px rgba(77, 208, 167, 0.7);
}

.hero-title {
  margin: 0;
  font-size: clamp(1.9rem, 3.6vw, 2.85rem);
  line-height: 1.12;
  letter-spacing: -0.02em;
  color: var(--text);
}

.accent-text {
  color: var(--accent);
}

.hero-lede {
  margin: 0;
  font-size: 0.98rem;
  line-height: 1.65;
  color: #b7c4d4;
  max-width: 58ch;
}

.hero-lede strong {
  color: var(--text);
  font-weight: 600;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 4px;
}

.btn-lg {
  padding: 11px 18px;
  font-size: 0.88rem;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.text-link {
  border: none;
  background: transparent;
  color: var(--muted);
  padding: 8px 6px;
  font-size: 0.84rem;
}

.text-link:hover:not(:disabled) {
  background: transparent;
  color: var(--accent);
}

.hero-live-note {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 4px;
}

/* --------------------------------------------------------- hero stage card */

.stage-card {
  background: linear-gradient(180deg, rgba(19, 28, 39, 0.96), rgba(14, 20, 28, 0.98));
  border: 1px solid var(--border-strong);
  border-radius: 14px;
  padding: 16px 18px;
  display: grid;
  gap: 14px;
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.35);
  min-width: 0;
}

.stage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.stage-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
  padding: 4px;
  background: #0a0f15;
  border: 1px solid var(--border);
  border-radius: 10px;
}

.stage-tab {
  border: 1px solid transparent;
  background: transparent;
  color: var(--muted);
  font-family: var(--mono);
  font-size: 0.7rem;
  padding: 7px 8px;
  border-radius: 7px;
  text-align: center;
}

.stage-tab.active {
  background: #132420;
  border-color: var(--accent-dim);
  color: var(--text);
}

.stage-body {
  display: grid;
  gap: 10px;
}

.stage-body h3 {
  margin: 0;
  font-size: 0.98rem;
  color: var(--text);
}

.stage-body p {
  margin: 0;
  line-height: 1.55;
}

.stage-call {
  display: grid;
  gap: 4px;
  padding: 10px 12px;
  background: #090e14;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.endpoint {
  color: var(--accent);
  font-size: 0.76rem;
}

.decision {
  font-size: 0.74rem;
  color: #cbd7e6;
}

.stage-fields {
  margin: 0;
  display: grid;
  gap: 8px;
}

.stage-field {
  display: grid;
  gap: 2px;
  padding-bottom: 8px;
  border-bottom: 1px solid #16202c;
}

.stage-field:last-child {
  padding-bottom: 0;
  border-bottom: none;
}

.stage-field dt {
  font-family: var(--mono);
  font-size: 0.66rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}

.stage-field dd {
  margin: 0;
  font-size: 0.78rem;
  color: var(--text);
  word-break: break-all;
}

.hash-inline {
  color: #bfe8db;
  font-size: 0.74rem;
}

.stage-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  padding-top: 10px;
  border-top: 1px solid var(--border);
}

/* ----------------------------------------------------------- metrics strip */

.metrics-strip {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.metric-card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  display: grid;
  gap: 6px;
  align-content: start;
}

.metric-value {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.metric-value strong {
  font-size: 1.65rem;
  line-height: 1;
  color: var(--text);
  font-family: var(--mono);
}

.metric-value span {
  font-size: 0.72rem;
  color: var(--accent);
}

.metric-card h3 {
  margin: 0;
  font-size: 0.86rem;
  color: var(--text);
}

.metric-card p {
  margin: 0;
  line-height: 1.5;
}

/* ---------------------------------------------------------------- sections */

.section {
  display: grid;
  gap: 18px;
}

.section-head {
  display: grid;
  gap: 6px;
  max-width: 72ch;
}

.section-kicker {
  font-size: 0.7rem;
  letter-spacing: 0.08em;
  color: var(--accent);
  text-transform: uppercase;
}

.section-head h2 {
  margin: 0;
  font-size: clamp(1.25rem, 2.2vw, 1.65rem);
  letter-spacing: -0.01em;
}

.section-head p {
  margin: 0;
  font-size: 0.9rem;
  line-height: 1.6;
}

/* ----------------------------------------------------------------- pillars */

.pillars-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.pillar-card {
  background: var(--panel);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px;
  display: grid;
  gap: 8px;
  align-content: start;
}

.pillar-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pillar-index {
  color: var(--accent);
  font-size: 0.8rem;
  font-weight: 700;
}

.pillar-tag {
  font-size: 0.66rem;
  color: var(--muted);
  border: 1px solid var(--border);
  padding: 2px 8px;
  border-radius: 999px;
}

.pillar-card h3 {
  margin: 4px 0 0;
  font-size: 1rem;
}

.pillar-sub {
  margin: 0;
  font-size: 0.78rem;
  color: var(--accent);
  font-family: var(--mono);
}

.pillar-body {
  margin: 4px 0 0;
  line-height: 1.6;
}

/* ---------------------------------------------------------------- workflow */

.workflow-grid {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.workflow-card {
  background: var(--panel-2);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px;
  display: grid;
  gap: 6px;
  align-content: start;
}

.workflow-num {
  color: var(--accent);
  font-size: 0.74rem;
  font-weight: 700;
}

.workflow-card h3 {
  margin: 0;
  font-size: 0.9rem;
}

.workflow-card p {
  margin: 0;
  line-height: 1.5;
}

/* ---------------------------------------------------------------- evidence */

.evidence-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 16px;
  align-items: start;
}

.evidence-list {
  margin: 0;
  display: grid;
  gap: 10px;
}

.evidence-row {
  display: grid;
  gap: 4px;
  padding-bottom: 10px;
  border-bottom: 1px solid #16202c;
}

.evidence-row:last-child {
  padding-bottom: 0;
  border-bottom: none;
}

.evidence-row dt {
  font-family: var(--mono);
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}

.evidence-row dd {
  margin: 0;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.copy-btn {
  flex-shrink: 0;
}

.verify-card {
  display: grid;
  gap: 12px;
}

.verify-card p {
  margin: 0;
  line-height: 1.55;
}

.honest-note ul {
  margin: 6px 0 0;
  padding-left: 16px;
  display: grid;
  gap: 4px;
}

/* ------------------------------------------------------------- closing cta */

.closing-cta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  padding: 24px 26px;
  border-radius: 14px;
  border: 1px solid var(--accent-dim);
  background:
    radial-gradient(600px 200px at 90% 50%, rgba(77, 208, 167, 0.12), transparent 70%),
    var(--panel);
}

.closing-copy {
  display: grid;
  gap: 6px;
  max-width: 60ch;
}

.closing-copy h2 {
  margin: 0;
  font-size: 1.3rem;
}

.closing-copy p {
  margin: 0;
  font-size: 0.88rem;
  line-height: 1.55;
}

/* -------------------------------------------------------------- responsive */

@media (max-width: 1040px) {
  .hero-grid,
  .evidence-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .metrics-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .pillars-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .workflow-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .metrics-strip,
  .workflow-grid,
  .stage-tabs {
    grid-template-columns: minmax(0, 1fr);
  }

  .closing-cta {
    padding: 18px;
  }
}
</style>
