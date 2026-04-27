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
        <BaseIcon class="error-boundary__icon" name="alert" :size="40" color="#f59e0b" title="错误" />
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

interface Props {
  title?: string
  message?: string
  showDetails?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: 'Something went wrong',
  message: '',
  showDetails: false,
})

const emit = defineEmits<{
  error: [error: Error]
}>()

const error = ref<Error | null>(null)
const errorMessage = ref('An unexpected error occurred')
const errorDetail = ref('')

const shouldShowDetails = computed(() => {
  return props.showDetails && error.value
})

onErrorCaptured((err: any) => {
  error.value = err instanceof Error ? err : new Error(String(err))
  errorMessage.value = err.message || 'An unexpected error occurred'
  errorDetail.value = err.stack || String(err)
  
  console.error('[ErrorBoundary] Captured error:', err)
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
  padding: 32rpx;
  background: #f5f5f5;
}

.error-boundary__content {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: #fff;
  padding: 40rpx;
  border-radius: 12rpx;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  max-width: 500rpx;
}

.error-boundary__icon {
  font-size: 80rpx;
  margin-bottom: 16rpx;
}

.error-boundary__title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 8rpx;
  text-align: center;
}

.error-boundary__message {
  font-size: 28rpx;
  color: #666;
  text-align: center;
  margin-bottom: 32rpx;
  line-height: 1.5;
}

.error-boundary__actions {
  display: flex;
  gap: 12rpx;
  width: 100%;
  margin-bottom: 24rpx;
}

.error-boundary__btn {
  flex: 1;
  padding: 12rpx 20rpx;
  border-radius: 8rpx;
  border: none;
  background: #4361ee;
  color: #fff;
  font-size: 26rpx;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.3s ease;
}

.error-boundary__btn:active {
  opacity: 0.8;
  transform: scale(0.98);
}

.error-boundary__btn--secondary {
  background: #e0e0e0;
  color: #333;
}

.error-boundary__detail {
  width: 100%;
  padding: 16rpx;
  background: #f9f9f9;
  border-radius: 8rpx;
  border: 1px solid #eee;
  max-height: 200rpx;
  overflow-y: auto;
}

.error-boundary__detail-title {
  display: block;
  font-size: 24rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 8rpx;
}

.error-boundary__detail-text {
  display: block;
  font-size: 20rpx;
  color: #666;
  font-family: monospace;
  white-space: pre-wrap;
  word-break: break-all;
  line-height: 1.4;
}
</style>
