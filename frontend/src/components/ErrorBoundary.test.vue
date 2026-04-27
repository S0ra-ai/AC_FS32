<!-- 
  ErrorBoundary 组件集成测试示例
  该文件展示如何在实际应用中使用 ErrorBoundary 组件
-->

<template>
  <view class="test-container">
    <view class="test-header">
      <text class="test-title">ErrorBoundary 测试</text>
    </view>

    <!-- 测试 1: 基础用法 -->
    <view class="test-card">
      <text class="test-subtitle">测试 1: 基础错误捕获</text>
      <ErrorBoundary
        title="组件加载失败"
        message="这是一个测试错误"
        @error="onError"
      >
        <BuggyComponent v-if="showBuggy" />
        <view v-else class="success-message">
          ✅ 组件加载成功
        </view>
      </ErrorBoundary>
      <button @click="toggleBuggy" class="action-btn">
        {{ showBuggy ? '隐藏' : '显示' }} 有问题的组件
      </button>
    </view>

    <!-- 测试 2: 自定义错误详情 -->
    <view class="test-card">
      <text class="test-subtitle">测试 2: 显示错误堆栈</text>
      <ErrorBoundary
        title="详细错误信息"
        message="开发者模式已启用"
        :showDetails="isDev"
        @error="onError"
      >
        <BuggyComponent v-if="showBuggy2" />
        <view v-else class="success-message">
          ✅ 组件加载成功
        </view>
      </ErrorBoundary>
      <button @click="toggleBuggy2" class="action-btn">
        {{ showBuggy2 ? '隐藏' : '显示' }} 有问题的组件（dev: {{ isDev }}）
      </button>
    </view>

    <!-- 测试 3: 自定义 Fallback -->
    <view class="test-card">
      <text class="test-subtitle">测试 3: 自定义错误 UI</text>
      <ErrorBoundary @error="onError">
        <template #fallback="{ error, retry }">
          <view class="custom-error">
            <view class="custom-error__icon">❌</view>
            <view class="custom-error__title">自定义错误界面</view>
            <view class="custom-error__message">
              {{ error.message }}
            </view>
            <view class="custom-error__actions">
              <button @click="retry" class="custom-error__btn">
                重新尝试
              </button>
            </view>
          </view>
        </template>
        
        <BuggyComponent v-if="showBuggy3" />
        <view v-else class="success-message">
          ✅ 组件加载成功
        </view>
      </ErrorBoundary>
      <button @click="toggleBuggy3" class="action-btn">
        {{ showBuggy3 ? '隐藏' : '显示' }} 有问题的组件
      </button>
    </view>

    <!-- 错误日志 -->
    <view class="test-card">
      <text class="test-subtitle">捕获的错误日志</text>
      <view class="error-log">
        <view v-if="errors.length === 0" class="empty-message">
          暂无错误记录
        </view>
        <view v-for="(err, idx) in errors" :key="idx" class="error-item">
          <text class="error-item__time">{{ err.time }}</text>
          <text class="error-item__message">{{ err.message }}</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import ErrorBoundary from './ErrorBoundary.vue'

// 有问题的组件（用于测试）
const BuggyComponent = {
  setup() {
    throw new Error('这是一个意图引发的错误用于测试')
  },
  template: '<view>This should never render</view>',
}

const isDev = import.meta.env.DEV

const showBuggy = ref(false)
const showBuggy2 = ref(false)
const showBuggy3 = ref(false)

const errors = ref<Array<{ time: string; message: string }>>([])

function toggleBuggy() {
  showBuggy.value = !showBuggy.value
}

function toggleBuggy2() {
  showBuggy2.value = !showBuggy2.value
}

function toggleBuggy3() {
  showBuggy3.value = !showBuggy3.value
}

function onError(error: Error) {
  const now = new Date()
  const time = now.toLocaleTimeString()
  errors.value.unshift({
    time,
    message: error.message,
  })
  console.error('[ErrorBoundary Test] Error captured:', error)
}
</script>

<style scoped>
.test-container {
  padding: 20rpx;
  background: #f5f5f5;
  min-height: 100vh;
}

.test-header {
  margin-bottom: 32rpx;
  padding: 20rpx;
  background: #fff;
  border-radius: 8rpx;
}

.test-title {
  font-size: 36rpx;
  font-weight: bold;
  color: #333;
}

.test-card {
  margin-bottom: 20rpx;
  padding: 20rpx;
  background: #fff;
  border-radius: 8rpx;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.test-subtitle {
  display: block;
  font-size: 28rpx;
  font-weight: bold;
  color: #555;
  margin-bottom: 16rpx;
}

.success-message {
  padding: 20rpx;
  background: #d4edda;
  border-radius: 6rpx;
  color: #155724;
  text-align: center;
  font-size: 26rpx;
  margin-bottom: 16rpx;
}

.action-btn {
  width: 100%;
  padding: 12rpx 20rpx;
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 6rpx;
  font-size: 26rpx;
  font-weight: bold;
  margin-top: 16rpx;
  cursor: pointer;
  transition: all 0.3s ease;
}

.action-btn:active {
  opacity: 0.8;
  transform: scale(0.98);
}

.custom-error {
  padding: 40rpx 20rpx;
  background: #fff3cd;
  border-radius: 8rpx;
  text-align: center;
}

.custom-error__icon {
  font-size: 80rpx;
  margin-bottom: 16rpx;
}

.custom-error__title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 8rpx;
}

.custom-error__message {
  font-size: 26rpx;
  color: #666;
  margin-bottom: 24rpx;
  word-break: break-word;
}

.custom-error__actions {
  display: flex;
  gap: 12rpx;
}

.custom-error__btn {
  flex: 1;
  padding: 12rpx 20rpx;
  background: #ffc107;
  color: #333;
  border: none;
  border-radius: 6rpx;
  font-size: 26rpx;
  font-weight: bold;
  cursor: pointer;
}

.error-log {
  max-height: 300rpx;
  overflow-y: auto;
  border: 1px solid #eee;
  border-radius: 6rpx;
  padding: 12rpx;
}

.empty-message {
  padding: 20rpx;
  text-align: center;
  color: #999;
  font-size: 26rpx;
}

.error-item {
  display: flex;
  flex-direction: column;
  padding: 8rpx;
  border-bottom: 1px solid #f0f0f0;
  font-size: 24rpx;
}

.error-item:last-child {
  border-bottom: none;
}

.error-item__time {
  color: #999;
  font-size: 20rpx;
  margin-bottom: 4rpx;
}

.error-item__message {
  color: #d32f2f;
  word-break: break-word;
}
</style>
