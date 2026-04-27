<template>
  <view class="progress-ring" :style="ringStyle" role="progressbar" :aria-valuenow="clampedValue" :aria-valuemin="0" :aria-valuemax="max">
    <view class="progress-ring__inner">
      <slot><text class="progress-ring__label">{{ displayText }}</text></slot>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{ value: number; max?: number; size?: number; stroke?: number; tone?: 'primary' | 'success' | 'warning' | 'danger'; label?: string }>(), { max: 100, size: 64, stroke: 6, tone: 'primary', label: '' })
const clampedValue = computed(() => Math.min(Math.max(props.value, 0), props.max))
const percent = computed(() => (props.max <= 0 ? 0 : Math.round((clampedValue.value / props.max) * 100)))
const toneColor = computed(() => ({ primary: 'var(--brand-primary)', success: '#34c759', warning: '#ffcc00', danger: '#ff3b30' }[props.tone]))
const ringStyle = computed(() => ({
  width: `${props.size}px`,
  height: `${props.size}px`,
  padding: `${props.stroke}px`,
  background: `conic-gradient(${toneColor.value} ${percent.value}%, var(--fill-primary) 0)`,
}))
const displayText = computed(() => props.label || `${percent.value}%`)
</script>

<style scoped>
.progress-ring { display: inline-flex; align-items: center; justify-content: center; border-radius: var(--radius-pill); box-sizing: border-box; }
.progress-ring__inner { display: flex; align-items: center; justify-content: center; width: 100%; height: 100%; border-radius: var(--radius-pill); background: var(--bg-tertiary); }
.progress-ring__label { color: var(--text-primary); font-size: var(--font-size-footnote); line-height: var(--line-height-footnote); font-weight: var(--font-weight-semibold); }
</style>
