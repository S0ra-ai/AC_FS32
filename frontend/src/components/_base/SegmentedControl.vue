<template>
  <view class="segmented" role="tablist" :aria-label="ariaLabel">
    <button
      v-for="option in options"
      :key="option.value"
      class="segmented__item"
      :class="{ 'segmented__item--active': option.value === modelValue }"
      type="button"
      :disabled="option.disabled"
      @click="select(option)"
    >
      <BaseIcon v-if="option.icon" :name="option.icon" :size="16" aria-hidden />
      <text>{{ option.label }}</text>
    </button>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from './Icon.vue'

export interface SegmentedOption {
  label: string
  value: string
  icon?: string
  disabled?: boolean
}

const props = withDefaults(defineProps<{
  options: SegmentedOption[]
  modelValue: string
  ariaLabel?: string
}>(), { ariaLabel: '分段控件' })

const emit = defineEmits<{
  'update:modelValue': [value: string]
  change: [option: SegmentedOption]
}>()

function select(option: SegmentedOption): void {
  if (option.disabled || option.value === props.modelValue) return
  emit('update:modelValue', option.value)
  emit('change', option)
}
</script>

<style scoped>
.segmented { display: flex; gap: 2px; padding: 2px; border-radius: var(--radius-pill); background: var(--fill-primary); }
.segmented__item { flex: 1; display: flex; align-items: center; justify-content: center; gap: var(--spacing-4); min-height: 32px; padding: var(--spacing-4) var(--spacing-12); border: 0; border-radius: var(--radius-pill); color: var(--text-secondary); background: transparent; font-size: var(--font-size-subhead); line-height: var(--line-height-subhead); transition: all var(--duration-fast) var(--easing-ios); }
.segmented__item::after { border: 0; }
.segmented__item--active { color: var(--text-primary); background: var(--bg-tertiary); box-shadow: var(--shadow-sm); }
.segmented__item:disabled { opacity: 0.45; }
</style>
