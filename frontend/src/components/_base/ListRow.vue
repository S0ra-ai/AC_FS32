<template>
  <button class="list-row" :class="{ 'list-row--clickable': clickable || !!to, 'list-row--disabled': disabled }" type="button" :disabled="disabled" @click="handleClick">
    <view v-if="icon || $slots.icon" class="list-row__icon"><slot name="icon"><BaseIcon :name="icon" :size="20" aria-hidden /></slot></view>
    <view class="list-row__content">
      <view class="list-row__line"><text class="list-row__title">{{ title }}</text><slot name="title-extra" /></view>
      <text v-if="subtitle" class="list-row__subtitle">{{ subtitle }}</text>
    </view>
    <view class="list-row__trailing"><slot name="trailing"><text v-if="value" class="list-row__value">{{ value }}</text><BaseIcon v-if="chevron" name="chevron" :size="18" aria-hidden /></slot></view>
  </button>
</template>

<script setup lang="ts">
const props = withDefaults(defineProps<{
  title: string
  subtitle?: string
  value?: string
  icon?: string
  chevron?: boolean
  clickable?: boolean
  disabled?: boolean
  to?: string
}>(), { subtitle: '', value: '', icon: '', chevron: false, clickable: false, disabled: false, to: '' })

import BaseIcon from './Icon.vue'

const emit = defineEmits<{ click: [] }>()

function handleClick(): void {
  if (props.disabled) return
  if (props.to) {
    uni.navigateTo({ url: props.to })
    return
  }
  if (props.clickable || props.chevron) emit('click')
}
</script>

<style scoped>
.list-row { display: flex; align-items: center; width: 100%; min-height: 52px; padding: 0 var(--spacing-16); border: 0; border-bottom: 1px solid var(--separator); color: var(--text-primary); background: var(--bg-tertiary); text-align: left; }
.list-row::after { border: 0; }
.list-row:last-child { border-bottom: 0; }
.list-row--clickable:active { background: var(--fill-primary); }
.list-row--disabled { opacity: 0.45; }
.list-row__icon { display: flex; align-items: center; justify-content: center; width: 32px; height: 32px; margin-right: var(--spacing-12); border-radius: var(--radius-md); color: var(--brand-primary); background: var(--fill-primary); }
.list-row__content { flex: 1; min-width: 0; padding: var(--spacing-10, 10px) 0; }
.list-row__line { display: flex; align-items: center; gap: var(--spacing-8); }
.list-row__title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: var(--font-size-body); line-height: var(--line-height-body); }
.list-row__subtitle { margin-top: 2px; color: var(--text-secondary); font-size: var(--font-size-footnote); line-height: var(--line-height-footnote); }
.list-row__trailing { display: flex; align-items: center; gap: var(--spacing-8); margin-left: var(--spacing-12); color: var(--text-secondary); }
.list-row__value { font-size: var(--font-size-callout); line-height: var(--line-height-callout); }
</style>
