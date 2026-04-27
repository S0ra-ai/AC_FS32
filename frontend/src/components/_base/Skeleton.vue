<template>
  <view class="skeleton" :class="[`skeleton--${variant}`]" :style="rootStyle">
    <view v-if="variant === 'avatar'" class="skeleton__avatar" />
    <template v-else>
      <view v-for="line in normalizedLines" :key="line" class="skeleton__line" :style="{ width: lineWidth(line) }" />
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{ variant?: 'text' | 'card' | 'avatar'; lines?: number; height?: string }>(), { variant: 'text', lines: 3, height: '' })
const normalizedLines = computed(() => Array.from({ length: Math.max(1, props.lines) }, (_, i) => i + 1))
const rootStyle = computed(() => (props.height ? { minHeight: props.height } : {}))
function lineWidth(line: number): string { return line === normalizedLines.value.length ? '62%' : '100%' }
</script>

<style scoped>
.skeleton { display: flex; flex-direction: column; gap: var(--spacing-8); width: 100%; }
.skeleton--card { padding: var(--spacing-16); border-radius: var(--radius-xl); background: var(--bg-tertiary); }
.skeleton__line,
.skeleton__avatar { position: relative; overflow: hidden; background: var(--fill-primary); }
.skeleton__line { height: 14px; border-radius: var(--radius-pill); }
.skeleton__avatar { width: 48px; height: 48px; border-radius: var(--radius-pill); }
.skeleton__line::after,
.skeleton__avatar::after { content: ''; position: absolute; inset: 0; transform: translateX(-100%); background: linear-gradient(90deg, transparent, rgba(255,255,255,.36), transparent); animation: shimmer 1.2s infinite; }
@keyframes shimmer { to { transform: translateX(100%); } }
</style>
