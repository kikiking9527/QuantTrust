<script setup lang="ts">
import type { Tone } from '../ui'

defineProps<{
  label: string
  tone?: Tone
  title?: string
}>()
</script>

<template>
  <span class="pill" :class="tone ?? 'muted'" :title="title">{{ label }}</span>
</template>
