<template>
  <button class="ios-switch" :class="{ 'ios-switch--on': modelValue, 'ios-switch--disabled': disabled }" type="button" role="switch" :aria-checked="modelValue" :disabled="disabled" @click="toggle">
    <view class="ios-switch__thumb" />
  </button>
</template>

<script setup lang="ts">
const props = withDefaults(defineProps<{ modelValue: boolean; disabled?: boolean }>(), { disabled: false })
const emit = defineEmits<{ 'update:modelValue': [value: boolean]; change: [value: boolean] }>()
function toggle(): void {
  if (props.disabled) return
  const next = !props.modelValue
  emit('update:modelValue', next)
  emit('change', next)
}
</script>

<style scoped>
.ios-switch { position: relative; width: 51px; height: 31px; padding: 2px; border: 0; border-radius: var(--radius-pill); background: var(--fill-primary); transition: background var(--duration-fast) var(--easing-ios); }
.ios-switch::after { border: 0; }
.ios-switch__thumb { width: 27px; height: 27px; border-radius: var(--radius-pill); background: #fff; box-shadow: var(--shadow-md); transform: translateX(0); transition: transform var(--duration-fast) var(--easing-ios); }
.ios-switch--on { background: var(--brand-primary); }
.ios-switch--on .ios-switch__thumb { transform: translateX(20px); }
.ios-switch--disabled { opacity: 0.45; }
</style>
