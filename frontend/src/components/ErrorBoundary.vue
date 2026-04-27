<template>
  <view v-if="error">
    <slot
      v-if="$slots.fallback"
      name="fallback"
      :error="error"
      :retry="handleRetry"
    />
    <view v-else class="error-boundary">
      <view class="error-boundary__content">
        <view class="error-boundary__icon-wrap">
          <BaseIcon class="error-boundary__icon" name="alert" :size="34" title="错误" />
        </view>
        <text class="error-boundary__title">{{ title }}</text>
        <text v-if="message" class="error-boundary__message">{{ message }}</text>
        <text v-else class="error-boundary__message">{{ errorMessage }}</text>
        
        <view class="error-boundary__actions">
          <button class="error-boundary__btn" @click="handleRetry">
            重试
          </button>
          <button class="error-boundary__btn error-boundary__btn--secondary" @click="goHome">
            返回首页
          </button>
        </view>

        <view v-if="shouldShowDetails" class="error-boundary__detail">
          <text class="error-boundary__detail-title">错误详情</text>
          <text class="error-boundary__detail-text">{{ errorDetail }}</text>
        </view>
      </view>
    </view>
  </view>
  <slot v-else />
</template>

<script setup lang="ts">
import { ref, onErrorCaptured, computed } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'
import { logError } from '@/utils/error'
import { errorToastFromError } from '@/utils/toast'

interface Props {
  title?: string
  message?: string
  showDetails?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '页面暂时不可用',
  message: '',
  showDetails: false,
})

const emit = defineEmits<{
  error: [error: Error]
}>()

const error = ref<Error | null>(null)
const errorMessage = ref('发生未知错误，请稍后重试')
const errorDetail = ref('')

const shouldShowDetails = computed(() => {
  return props.showDetails && error.value
})

onErrorCaptured((err: any) => {
  error.value = err instanceof Error ? err : new Error(String(err))
  errorMessage.value = err.message || 'An unexpected error occurred'
  errorDetail.value = err.stack || String(err)

  logError(err, 'ErrorBoundary')
  errorToastFromError(err, '页面渲染失败，请重试')
  emit('error', error.value)

  return false
})

function handleRetry() {
  error.value = null
}

function goHome() {
  // 返回首页
  uni.reLaunch({
    url: '/pages/index/index',
  })
}
</script>

<style scoped>
.error-boundary {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 48rpx 32rpx;
  background: var(--bg-secondary, #f2f2f7);
}

.error-boundary__content {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: var(--material-thick, rgba(255, 255, 255, 0.86));
  padding: 48rpx 40rpx;
  border-radius: var(--radius-xxl, 22px);
  box-shadow: var(--shadow-lg, 0 8px 24px rgba(0, 0, 0, 0.1));
  border: 1px solid var(--separator, rgba(60, 60, 67, 0.29));
  max-width: 620rpx;
  backdrop-filter: var(--backdrop-filter, blur(20px) saturate(180%));
}

.error-boundary__icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 72rpx;
  height: 72rpx;
  color: var(--color-warning, #ff9500);
  background: rgba(255, 149, 0, 0.14);
  border-radius: var(--radius-pill, 9999px);
  margin-bottom: 16rpx;
}

.error-boundary__title {
  font-size: var(--font-size-title-3, 20px);
  line-height: var(--line-height-title-3, 25px);
  font-weight: var(--font-weight-title-3, 600);
  color: var(--text-primary, #111);
  margin-bottom: 8rpx;
  text-align: center;
}

.error-boundary__message {
  font-size: var(--font-size-subhead, 15px);
  line-height: var(--line-height-subhead, 20px);
  color: var(--text-secondary, rgba(60, 60, 67, 0.6));
  text-align: center;
  margin-bottom: 32rpx;
}

.error-boundary__actions {
  display: flex;
  gap: 16rpx;
  width: 100%;
  margin-bottom: 24rpx;
}

.error-boundary__btn {
  flex: 1;
  min-height: 44px;
  padding: 0 20rpx;
  border-radius: var(--radius-pill, 9999px);
  border: none;
  background: var(--brand-primary, #007aff);
  color: #fff;
  font-size: var(--font-size-footnote, 13px);
  font-weight: var(--font-weight-semibold, 600);
  cursor: pointer;
  transition: all 0.3s ease;
}

.error-boundary__btn:active {
  opacity: 0.8;
  transform: scale(0.98);
}

.error-boundary__btn--secondary {
  background: var(--fill-primary, rgba(120, 120, 128, 0.2));
  color: var(--text-primary, #111);
}

.error-boundary__detail {
  width: 100%;
  padding: 16rpx;
  background: var(--bg-secondary, #f2f2f7);
  border-radius: var(--radius-md, 10px);
  border: 1px solid var(--separator, rgba(60, 60, 67, 0.29));
  max-height: 200rpx;
  overflow-y: auto;
}

.error-boundary__detail-title {
  display: block;
  font-size: 24rpx;
  font-weight: bold;
  color: var(--text-primary, #111);
  margin-bottom: 8rpx;
}

.error-boundary__detail-text {
  display: block;
  font-size: 20rpx;
  color: var(--text-secondary, rgba(60, 60, 67, 0.6));
  font-family: var(--font-mono, monospace);
  white-space: pre-wrap;
  word-break: break-all;
  line-height: 1.4;
}
</style>
