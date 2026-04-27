<template>
  <view class="tab-bar" :class="{ 'tab-bar--frosted': frosted }">
    <button
      v-for="item in items"
      :key="item.key"
      class="tab-bar__item"
      :class="{ 'tab-bar__item--active': item.key === modelValue }"
      type="button"
      :disabled="item.disabled"
      @click="select(item)"
    >
      <BaseIcon v-if="item.icon" :name="item.icon" :size="22" aria-hidden />
      <text class="tab-bar__label">{{ item.label }}</text>
      <Badge v-if="item.badge" class="tab-bar__badge" :content="item.badge" size="sm" tone="danger" />
    </button>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from './Icon.vue'
import Badge from './Badge.vue'

export interface TabBarItem {
  key: string
  label: string
  icon?: string
  badge?: string | number
  disabled?: boolean
}

const props = withDefaults(defineProps<{
  items: TabBarItem[]
  modelValue: string
  frosted?: boolean
}>(), { frosted: true })

const emit = defineEmits<{
  'update:modelValue': [value: string]
  change: [item: TabBarItem]
}>()

function select(item: TabBarItem): void {
  if (item.disabled || item.key === props.modelValue) return
  emit('update:modelValue', item.key)
  emit('change', item)
}
</script>

<style scoped>
.tab-bar {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  min-height: calc(50px + env(safe-area-inset-bottom));
  padding: var(--spacing-4) var(--spacing-8) calc(var(--spacing-4) + env(safe-area-inset-bottom));
  border-top: 1px solid var(--separator);
  background: var(--bg-primary);
}
.tab-bar--frosted {
  background: var(--material-chrome);
  backdrop-filter: var(--backdrop-filter);
  -webkit-backdrop-filter: var(--backdrop-filter);
}
.tab-bar__item {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-width: 0;
  min-height: 44px;
  padding: var(--spacing-4);
  border: 0;
  background: transparent;
  color: var(--text-secondary);
}
.tab-bar__item::after { border: 0; }
.tab-bar__item--active { color: var(--brand-primary); }
.tab-bar__label {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--font-size-caption-2);
  line-height: var(--line-height-caption-2);
}
.tab-bar__badge { position: absolute; top: 2px; right: 18%; }
</style>
