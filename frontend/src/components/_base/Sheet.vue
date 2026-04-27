<template>
  <view v-if="modelValue" class="sheet" role="dialog" :aria-label="title || '操作面板'">
    <view class="sheet__mask" @click="handleMask" />
    <view class="sheet__panel" :class="[`sheet__panel--${placement}`]">
      <view class="sheet__grabber" />
      <view v-if="title || $slots.header" class="sheet__header">
        <slot name="header">
          <text class="sheet__title">{{ title }}</text>
          <button v-if="showClose" class="sheet__close" type="button" aria-label="关闭" @click="close">
            <BaseIcon name="x" :size="18" aria-hidden />
          </button>
        </slot>
      </view>
      <scroll-view scroll-y class="sheet__body">
        <slot />
      </scroll-view>
      <view v-if="$slots.footer" class="sheet__footer"><slot name="footer" /></view>
    </view>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from './Icon.vue'

const props = withDefaults(defineProps<{
  modelValue: boolean
  title?: string
  closeOnMask?: boolean
  showClose?: boolean
  placement?: 'bottom' | 'center'
}>(), {
  title: '',
  closeOnMask: true,
  showClose: true,
  placement: 'bottom',
})

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  close: []
}>()

function close(): void {
  emit('update:modelValue', false)
  emit('close')
}

function handleMask(): void {
  if (props.closeOnMask) close()
}
</script>

<style scoped>
.sheet { position: fixed; inset: 0; z-index: 1000; }
.sheet__mask { position: absolute; inset: 0; background: rgba(0, 0, 0, 0.32); }
.sheet__panel {
  position: absolute;
  left: var(--spacing-8);
  right: var(--spacing-8);
  display: flex;
  flex-direction: column;
  max-height: min(86vh, 720px);
  color: var(--text-primary);
  background: var(--material-thick);
  border: 1px solid var(--separator);
  border-radius: var(--radius-xxl) var(--radius-xxl) 0 0;
  box-shadow: var(--shadow-xl);
  backdrop-filter: var(--backdrop-filter);
  -webkit-backdrop-filter: var(--backdrop-filter);
}
.sheet__panel--bottom { bottom: 0; padding-bottom: env(safe-area-inset-bottom); }
.sheet__panel--center { top: 50%; transform: translateY(-50%); border-radius: var(--radius-xxl); }
.sheet__grabber { width: 36px; height: 5px; margin: var(--spacing-8) auto; border-radius: var(--radius-pill); background: var(--fill-primary); }
.sheet__header,
.sheet__footer { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); padding: var(--spacing-12) var(--spacing-16); }
.sheet__header { border-bottom: 1px solid var(--separator); }
.sheet__footer { border-top: 1px solid var(--separator); }
.sheet__title { font-size: var(--font-size-headline); line-height: var(--line-height-headline); font-weight: var(--font-weight-headline); }
.sheet__close { display: flex; align-items: center; justify-content: center; width: 32px; height: 32px; padding: 0; border: 0; border-radius: var(--radius-pill); color: var(--text-secondary); background: var(--fill-primary); }
.sheet__close::after { border: 0; }
.sheet__body { max-height: 65vh; padding: var(--spacing-16); box-sizing: border-box; }
</style>
