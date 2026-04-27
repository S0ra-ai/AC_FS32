<template>
  <view class="empty-state">
    <view class="empty-state__icon"><slot name="icon"><BaseIcon :name="icon" :size="44" :stroke-width="1.8" aria-hidden /></slot></view>
    <text class="empty-state__title">{{ title }}</text>
    <text v-if="description" class="empty-state__description">{{ description }}</text>
    <view v-if="$slots.action" class="empty-state__action"><slot name="action" /></view>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from './Icon.vue'
withDefaults(defineProps<{ title: string; description?: string; icon?: string }>(), { description: '', icon: 'info' })
</script>

<style scoped>
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: var(--spacing-8); min-height: 220px; padding: var(--spacing-32) var(--spacing-24); color: var(--text-secondary); text-align: center; }
.empty-state__icon { display: flex; align-items: center; justify-content: center; width: 72px; height: 72px; margin-bottom: var(--spacing-4); border-radius: var(--radius-xxl); color: var(--brand-primary); background: var(--fill-primary); }
.empty-state__title { color: var(--text-primary); font-size: var(--font-size-headline); line-height: var(--line-height-headline); font-weight: var(--font-weight-headline); }
.empty-state__description { max-width: 280px; font-size: var(--font-size-subhead); line-height: var(--line-height-subhead); }
.empty-state__action { margin-top: var(--spacing-12); }
</style>
