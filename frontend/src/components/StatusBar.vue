<script setup lang="ts">
import type { ApiStatus, Health } from '../api'
import { chainModeBadge } from '../ui'
import StatusPill from './StatusPill.vue'

defineProps<{
  health: Health | null
  status: ApiStatus | null
  error: string | null
  loading: boolean
}>()
</script>

<template>
  <div class="status-bar">
    <template v-if="loading">
      <StatusPill label="CONNECTING…" tone="muted" />
    </template>
    <template v-else-if="error">
      <StatusPill label="BACKEND UNREACHABLE" tone="danger" :title="error" />
    </template>
    <template v-else-if="health">
      <StatusPill
        :label="chainModeBadge(health.chain_mode).label"
        :tone="chainModeBadge(health.chain_mode).tone"
        :title="chainModeBadge(health.chain_mode).title"
      />
      <StatusPill
        :label="health.chain_write_available ? 'ANCHOR WRITE: ON' : 'ANCHOR WRITE: OFF'"
        :tone="health.chain_write_available ? 'ok' : 'muted'"
        :title="
          health.chain_write_available
            ? health.chain_mode === 'mock'
              ? 'Anchors are recorded by the mock adapter only.'
              : 'Each successful audit broadcasts a real signed transaction and is verified by readback.'
            : 'No adapter can write a chain commitment; audit events stay off-chain.'
        "
      />
      <span class="muted small mono">
        {{ health.chain_adapter }} · api {{ status?.api_version ?? '?' }}
      </span>
    </template>
  </div>
</template>

<style scoped>
.status-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
</style>
