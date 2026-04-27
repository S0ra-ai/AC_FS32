<template>
  <view class="context-menu">
    <view @longpress="open" @contextmenu.prevent="open"><slot /></view>
    <view v-if="isOpen" class="context-menu__layer">
      <view class="context-menu__mask" @click="close" />
      <view class="context-menu__panel">
        <button v-for="item in items" :key="item.key" class="context-menu__item" :class="{ 'context-menu__item--destructive': item.destructive }" type="button" :disabled="item.disabled" @click="select(item)">
          <BaseIcon v-if="item.icon" :name="item.icon" :size="18" aria-hidden />
          <text class="context-menu__label">{{ item.label }}</text>
        </button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import BaseIcon from './Icon.vue'

export interface ContextMenuItem {
  key: string
  label: string
  icon?: string
  destructive?: boolean
  disabled?: boolean
}

const props = defineProps<{ items: ContextMenuItem[] }>()
const emit = defineEmits<{ select: [item: ContextMenuItem]; open: []; close: [] }>()
const isOpen = ref(false)

function open(): void {
  if (props.items.length === 0) return
  isOpen.value = true
  emit('open')
}
function close(): void {
  isOpen.value = false
  emit('close')
}
function select(item: ContextMenuItem): void {
  if (item.disabled) return
  emit('select', item)
  close()
}
</script>

<style scoped>
.context-menu { display: inline-flex; }
.context-menu__layer { position: fixed; inset: 0; z-index: 1100; }
.context-menu__mask { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.08); }
.context-menu__panel { position: absolute; right: var(--spacing-16); bottom: calc(var(--spacing-24) + env(safe-area-inset-bottom)); min-width: 220px; overflow: hidden; border: 1px solid var(--separator); border-radius: var(--radius-xl); background: var(--material-thick); box-shadow: var(--shadow-xl); backdrop-filter: var(--backdrop-filter); -webkit-backdrop-filter: var(--backdrop-filter); }
.context-menu__item { display: flex; align-items: center; gap: var(--spacing-12); width: 100%; min-height: 48px; padding: 0 var(--spacing-16); border: 0; border-bottom: 1px solid var(--separator); color: var(--text-primary); background: transparent; text-align: left; }
.context-menu__item::after { border: 0; }
.context-menu__item:last-child { border-bottom: 0; }
.context-menu__item:active { background: var(--fill-primary); }
.context-menu__item--destructive { color: #ff3b30; }
.context-menu__label { font-size: var(--font-size-body); line-height: var(--line-height-body); }
</style>
