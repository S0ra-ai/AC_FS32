<template>
  <view class="toast-container" :class="`toast-container--${position}`">
    <transition-group name="toast" tag="view">
      <view
        v-for="toast in toasts"
        :key="toast.id"
        :class="['toast', `toast--${toast.type}`]"
        @click="remove(toast.id)"
      >
        <view class="toast__content">
          <view class="toast__icon-wrapper">
            <text
              v-if="toast.type !== 'loading'"
              class="toast__icon"
              :class="`toast__icon--${toast.type}`"
            >
              <BaseIcon :name="getIcon(toast.type)" :size="16" :stroke-width="2.4" aria-hidden />
            </text>
            <view v-else class="toast__loading-spinner" />
          </view>
          <text class="toast__message">{{ toast.message }}</text>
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
}

export interface ToastOptions {
  message: string
  type?: ToastType
  duration?: number
  position?: ToastPosition
  id?: string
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
  background: rgba(0, 0, 0, 0.8);
  color: #fff;
  padding: 16rpx 24rpx;
  border-radius: 6px;
  word-break: break-word;
  overflow: hidden;
  animation: fadeIn 0.1s ease-out;
  box-shadow: 0 4rpx 12rpx rgba(0, 0, 0, 0.15);
}

.toast--success {
  background: rgba(34, 197, 94, 0.95);
}

.toast--error {
  background: rgba(239, 68, 68, 0.95);
}

.toast--warning {
  background: rgba(251, 146, 60, 0.95);
}

.toast--info {
  background: rgba(59, 130, 246, 0.95);
}

.toast--loading {
  background: rgba(0, 0, 0, 0.8);
}

.toast__content {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.toast__icon-wrapper {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 24rpx;
}

.toast__icon {
  font-weight: bold;
  font-size: 28rpx;
  line-height: 1;
}

.toast__icon--success {
  color: #22c55e;
}

.toast__icon--error {
  color: #ef4444;
}

.toast__icon--warning {
  color: #fb9230;
}

.toast__icon--info {
  color: #3b82f6;
}

.toast__loading-spinner {
  width: 20rpx;
  height: 20rpx;
  border: 2rpx solid rgba(255, 255, 255, 0.3);
  border-top-color: #fff;
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.toast__message {
  font-size: 14px;
  line-height: 1.4;
  flex-grow: 1;
}

.toast__progress {
  height: 1px;
  background: rgba(255, 255, 255, 0.2);
  margin-top: 8rpx;
}

.toast__progress-bar {
  height: 100%;
  background: currentColor;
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
