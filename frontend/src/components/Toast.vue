<template>
  <view class="toast-container" :class="`toast-container--${position}`" aria-live="polite">
    <transition-group name="toast" tag="view">
      <view
        v-for="toast in toasts"
        :key="toast.id"
        :class="['toast', `toast--${toast.type}`]"
        @click="remove(toast.id)"
      >
        <view class="toast__content">
          <view class="toast__icon-wrapper" :class="`toast__icon-wrapper--${toast.type}`">
            <BaseIcon
              v-if="toast.type !== 'loading'"
              class="toast__icon"
              :name="getIcon(toast.type)"
              :size="17"
              :stroke-width="2.4"
              aria-hidden
            />
            <view v-else class="toast__loading-spinner" />
          </view>
          <view class="toast__text">
            <text v-if="toast.title" class="toast__title">{{ toast.title }}</text>
            <text class="toast__message">{{ toast.message }}</text>
          </view>
        </view>
        <view v-if="toast.duration" class="toast__progress">
          <view class="toast__progress-bar" :style="{ width: toast.progress + '%' }" />
        </view>
      </view>
    </transition-group>
  </view>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'

export type ToastType = 'success' | 'error' | 'warning' | 'info' | 'loading'
export type ToastPosition = 'top' | 'center' | 'bottom'

export interface ToastItem {
  message: string
  type: ToastType
  duration: number
  position: ToastPosition
  id: string
  progress: number
  title?: string
}

export interface ToastOptions {
  message: string
  type?: ToastType
  duration?: number
  position?: ToastPosition
  id?: string
  title?: string
}

const toasts = ref<ToastItem[]>([])
const timers = reactive<Record<string, any>>({})
const toastCount = ref(0)
const maxToasts = 3
const position = ref<ToastPosition>('center')

function getIcon(type: ToastType): string {
  const icons: Record<ToastType, string> = {
    success: 'check',
    error: 'x',
    warning: 'alert',
    info: 'info',
    loading: '',
  }
  return icons[type] || ''
}

function show(options: ToastOptions): string {
  // 限制同时显示的 Toast 数量
  if (toasts.value.length >= maxToasts) {
    const firstToast = toasts.value[0]
    remove(firstToast.id)
  }

  const id = options.id || `toast-${++toastCount.value}`
  const toast: ToastItem = {
    message: options.message,
    type: options.type || 'info',
    duration: options.duration ?? 1500,
    position: options.position || 'center',
    id,
    progress: 100,
    title: options.title,
  }

  toasts.value.push(toast)
  position.value = toast.position

  if (toast.duration > 0) {
    // 进度条动画
    let startTime = Date.now()
    const interval = setInterval(() => {
      const elapsed = Date.now() - startTime
      const progress = Math.max(0, 100 - (elapsed / toast.duration) * 100)
      const idx = toasts.value.findIndex(t => t.id === id)
      if (idx >= 0) {
        toasts.value[idx].progress = progress
      }
      if (elapsed >= toast.duration) {
        clearInterval(interval)
        remove(id)
      }
    }, 16)
    timers[id] = interval
  }

  return id
}

function remove(id: string) {
  const idx = toasts.value.findIndex(t => t.id === id)
  if (idx >= 0) {
    toasts.value.splice(idx, 1)
  }
  if (timers[id]) {
    clearInterval(timers[id])
    delete timers[id]
  }
}

function clear() {
  Object.values(timers).forEach(t => clearInterval(t))
  toasts.value = []
}

// 暴露给全局
defineExpose({ show, remove, clear, toasts })
</script>

<style scoped>
.toast-container {
  position: fixed;
  left: 50%;
  transform: translateX(-50%);
  pointer-events: none;
  z-index: 9999;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  max-width: 90%;
}

.toast-container--top {
  top: 40rpx;
}

.toast-container--center {
  top: 50%;
  transform: translate(-50%, -50%);
}

.toast-container--bottom {
  bottom: 20%;
}

.toast {
  pointer-events: auto;
  min-width: 280rpx;
  max-width: min(680rpx, 90vw);
  background: var(--material-thick, rgba(255, 255, 255, 0.86));
  color: var(--text-primary, #111);
  padding: 18rpx 22rpx;
  border-radius: var(--radius-xl, 18px);
  word-break: break-word;
  overflow: hidden;
  animation: fadeIn var(--duration-instant, 100ms) ease-out;
  box-shadow: var(--shadow-xl, 0 16px 48px rgba(0, 0, 0, 0.14));
  border: 1px solid var(--separator, rgba(60, 60, 67, 0.29));
  backdrop-filter: var(--backdrop-filter, blur(20px) saturate(180%));
}

.toast__content {
  display: flex;
  align-items: center;
  gap: 14rpx;
}

.toast__icon-wrapper {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36rpx;
  height: 36rpx;
  border-radius: var(--radius-pill, 9999px);
  background: var(--fill-primary, rgba(120, 120, 128, 0.2));
}

.toast__icon-wrapper--success {
  color: var(--color-success, #34c759);
  background: rgba(52, 199, 89, 0.14);
}

.toast__icon-wrapper--error {
  color: var(--color-danger, #ff3b30);
  background: rgba(255, 59, 48, 0.14);
}

.toast__icon-wrapper--warning {
  color: var(--color-warning, #ff9500);
  background: rgba(255, 149, 0, 0.16);
}

.toast__icon-wrapper--info {
  color: var(--brand-primary, #007aff);
  background: rgba(0, 122, 255, 0.14);
}

.toast__loading-spinner {
  width: 20rpx;
  height: 20rpx;
  border: 2rpx solid var(--fill-primary, rgba(120, 120, 128, 0.24));
  border-top-color: var(--brand-primary, #007aff);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.toast__text {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
}

.toast__title {
  font-size: var(--font-size-footnote, 13px);
  line-height: var(--line-height-footnote, 18px);
  font-weight: var(--font-weight-semibold, 600);
  color: var(--text-primary, #111);
}

.toast__message {
  font-size: var(--font-size-footnote, 13px);
  line-height: var(--line-height-footnote, 18px);
  flex-grow: 1;
  color: var(--text-secondary, rgba(60, 60, 67, 0.6));
}

.toast__progress {
  height: 1px;
  background: var(--fill-primary, rgba(120, 120, 128, 0.2));
  margin-top: 8rpx;
}

.toast__progress-bar {
  height: 100%;
  background: var(--brand-primary, #007aff);
  transition: width 50ms linear;
}

@keyframes fadeIn {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.toast-enter-active,
.toast-leave-active {
  transition: all 0.2s ease;
}

.toast-enter-from {
  opacity: 0;
  transform: scale(0.9);
}

.toast-leave-to {
  opacity: 0;
  transform: scale(0.9);
}
</style>
