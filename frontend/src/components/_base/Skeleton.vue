<template>
  <view class="skeleton" :class="[`skeleton--${variant}`, { 'skeleton--animated': animated }]" :style="rootStyle" aria-hidden="true">
    <view v-if="variant === 'avatar'" class="skeleton__avatar" />
    <template v-else-if="variant === 'list'">
      <view v-for="line in normalizedLines" :key="line" class="skeleton__row">
        <view class="skeleton__avatar skeleton__avatar--sm" />
        <view class="skeleton__row-body">
          <view class="skeleton__line" />
          <view class="skeleton__line skeleton__line--short" />
        </view>
      </view>
    </template>
    <template v-else-if="variant === 'dashboard'">
      <view class="skeleton__grid">
        <view v-for="line in normalizedLines" :key="line" class="skeleton__tile" />
      </view>
      <view class="skeleton__line" />
      <view class="skeleton__line skeleton__line--short" />
    </template>
    <template v-else>
      <view v-for="line in normalizedLines" :key="line" class="skeleton__line" :style="{ width: lineWidth(line) }" />
    </template>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  variant?: 'text' | 'card' | 'avatar' | 'list' | 'dashboard'
  lines?: number
  height?: string
  animated?: boolean
}>(), { variant: 'text', lines: 3, height: '', animated: true })
const normalizedLines = computed(() => Array.from({ length: Math.max(1, props.lines) }, (_, i) => i + 1))
const rootStyle = computed(() => (props.height ? { minHeight: props.height } : {}))
function lineWidth(line: number): string { return line === normalizedLines.value.length ? '62%' : '100%' }
</script>

<style scoped>
.skeleton { display: flex; flex-direction: column; gap: var(--spacing-12); width: 100%; }
.skeleton--card,
.skeleton--list,
.skeleton--dashboard { padding: var(--spacing-16); border-radius: var(--radius-xl); background: var(--material-regular); border: 1px solid var(--separator); }
.skeleton__line,
.skeleton__avatar,
.skeleton__tile { position: relative; overflow: hidden; background: var(--fill-primary); }
.skeleton__line { height: 14px; border-radius: var(--radius-pill); }
.skeleton__avatar { width: 48px; height: 48px; border-radius: var(--radius-pill); }
.skeleton__avatar--sm { width: 40px; height: 40px; }
.skeleton__row { display: flex; align-items: center; gap: var(--spacing-12); }
.skeleton__row-body { display: flex; flex: 1; min-width: 0; flex-direction: column; gap: var(--spacing-8); }
.skeleton__line--short { width: 58%; }
.skeleton__grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--spacing-12); }
.skeleton__tile { height: 80px; border-radius: var(--radius-lg); }
.skeleton__line::after,
.skeleton__avatar::after,
.skeleton__tile::after { content: ''; position: absolute; inset: 0; transform: translateX(-100%); background: linear-gradient(90deg, transparent, rgba(255,255,255,.36), transparent); animation: shimmer 1.2s infinite; }
.skeleton:not(.skeleton--animated) .skeleton__line::after,
.skeleton:not(.skeleton--animated) .skeleton__avatar::after,
.skeleton:not(.skeleton--animated) .skeleton__tile::after { animation: none; display: none; }
@keyframes shimmer { to { transform: translateX(100%); } }

@media (prefers-reduced-motion: reduce) {
  .skeleton__line::after,
  .skeleton__avatar::after,
  .skeleton__tile::after { animation: none; display: none; }
}
</style>
