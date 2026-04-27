<template>
  <view class="toast-test-page">
    <view class="page-header">
      <text class="page-title">Toast 通知测试</text>
      <text class="page-desc">测试所有 Toast 通知类型和功能</text>
    </view>

    <view class="test-section">
      <text class="section-title">基础类型</text>

      <button class="test-btn success-btn" @click="testSuccess">
        <text>✓ 成功通知</text>
      </button>

      <button class="test-btn error-btn" @click="testError">
        <text>✕ 错误通知</text>
      </button>

      <button class="test-btn warning-btn" @click="testWarning">
        <text>⚠ 警告通知</text>
      </button>

      <button class="test-btn info-btn" @click="testInfo">
        <text>ⓘ 信息通知</text>
      </button>
    </view>

    <view class="test-section">
      <text class="section-title">加载状态</text>

      <button class="test-btn loading-btn" @click="testLoading">
        <text>⟳ 加载中...</text>
      </button>

      <button class="test-btn" @click="testLoadingWithDismiss">
        <text>加载 + 自动关闭</text>
      </button>
    </view>

    <view class="test-section">
      <text class="section-title">位置测试</text>

      <button class="test-btn" @click="testPositionTop">
        <text>顶部通知</text>
      </button>

      <button class="test-btn" @click="testPositionCenter">
        <text>中间通知</text>
      </button>

      <button class="test-btn" @click="testPositionBottom">
        <text>底部通知</text>
      </button>
    </view>

    <view class="test-section">
      <text class="section-title">队列测试 (最多 3 个)</text>

      <button class="test-btn" @click="testMultipleToasts">
        <text>显示 5 个通知</text>
      </button>

      <button class="test-btn clear-btn" @click="testClear">
        <text>清除所有</text>
      </button>
    </view>

    <view class="test-section">
      <text class="section-title">自定义时长</text>

      <button class="test-btn" @click="testDuration1000">
        <text>显示 1 秒</text>
      </button>

      <button class="test-btn" @click="testDuration3000">
        <text>显示 3 秒</text>
      </button>

      <button class="test-btn" @click="testDurationInfinite">
        <text>永不关闭</text>
      </button>
    </view>

    <view class="log-section">
      <text class="section-title">操作日志</text>
      <view class="log-container">
        <view v-for="(log, idx) in logs" :key="idx" class="log-item">
          <text class="log-time">{{ log.time }}</text>
          <text class="log-msg">{{ log.msg }}</text>
        </view>
      </view>
      <button class="clear-log-btn" @click="clearLogs">
        <text>清除日志</text>
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import {
  showToast,
  successToast,
  errorToast,
  warningToast,
  infoToast,
  loadingToast,
  removeToast,
  clearToasts,
} from '@/utils/toast'

interface Log {
  time: string
  msg: string
}

const logs = ref<Log[]>([])
let loadingToastId: string | null = null

function addLog(msg: string) {
  const time = new Date().toLocaleTimeString('zh-CN')
  logs.value.unshift({ time, msg })
  if (logs.value.length > 20) {
    logs.value.pop()
  }
}

function clearLogs() {
  logs.value = []
  addLog('日志已清除')
}

function testSuccess() {
  successToast('保存成功！')
  addLog('✓ 成功通知')
}

function testError() {
  errorToast('网络连接失败')
  addLog('✕ 错误通知')
}

function testWarning() {
  warningToast('请确认操作')
  addLog('⚠ 警告通知')
}

function testInfo() {
  infoToast('这是一条信息')
  addLog('ⓘ 信息通知')
}

function testLoading() {
  loadingToastId = loadingToast('处理中...')
  addLog('⟳ 加载通知 (需手动关闭)')
  setTimeout(() => {
    if (loadingToastId) {
      removeToast(loadingToastId)
      addLog('✓ 加载通知已关闭')
    }
  }, 3000)
}

function testLoadingWithDismiss() {
  loadingToastId = loadingToast('准备中...')
  addLog('⟳ 加载通知 (3 秒后自动关闭)')
  setTimeout(() => {
    if (loadingToastId) {
      removeToast(loadingToastId)
      addLog('✓ 加载通知已自动关闭')
    }
  }, 3000)
}

function testPositionTop() {
  showToast('顶部通知', { type: 'info', position: 'top' })
  addLog('📍 顶部位置通知')
}

function testPositionCenter() {
  showToast('中间通知', { type: 'success', position: 'center' })
  addLog('📍 中间位置通知')
}

function testPositionBottom() {
  showToast('底部通知', { type: 'warning', position: 'bottom' })
  addLog('📍 底部位置通知')
}

function testMultipleToasts() {
  const messages = ['第一个', '第二个', '第三个', '第四个', '第五个']
  const types: Array<'success' | 'error' | 'warning' | 'info'> = [
    'success',
    'error',
    'warning',
    'info',
    'success',
  ]

  messages.forEach((msg, idx) => {
    setTimeout(() => {
      showToast(`Toast ${msg}`, { type: types[idx], duration: 2000 })
      addLog(`队列测试: ${msg} (${idx + 1}/5)`)
    }, idx * 300)
  })
}

function testClear() {
  clearToasts()
  addLog('🗑 已清除所有 Toast')
}

function testDuration1000() {
  showToast('1 秒后关闭', { type: 'info', duration: 1000 })
  addLog('⏱ 时长 1 秒')
}

function testDuration3000() {
  showToast('3 秒后关闭', { type: 'warning', duration: 3000 })
  addLog('⏱ 时长 3 秒')
}

function testDurationInfinite() {
  const id = showToast('点击关闭 或 点击"清除所有"', { type: 'loading', duration: 0 })
  addLog('⏱ 永不自动关闭')
}
</script>

<style scoped>
.toast-test-page {
  padding: 20rpx;
  background: #f5f5f5;
  min-height: 100vh;
}

.page-header {
  background: white;
  padding: 24rpx;
  border-radius: 8rpx;
  margin-bottom: 20rpx;
}

.page-title {
  display: block;
  font-size: 28rpx;
  font-weight: bold;
  color: #1a1d23;
  margin-bottom: 8rpx;
}

.page-desc {
  display: block;
  font-size: 12px;
  color: #999;
}

.test-section {
  background: white;
  padding: 20rpx;
  border-radius: 8rpx;
  margin-bottom: 20rpx;
}

.section-title {
  display: block;
  font-size: 16px;
  font-weight: bold;
  color: #1a1d23;
  margin-bottom: 12rpx;
  padding-bottom: 8rpx;
  border-bottom: 1px solid #eee;
}

.test-btn {
  display: block;
  width: 100%;
  padding: 12rpx 16rpx;
  margin-bottom: 8rpx;
  background: #4361ee;
  color: white;
  border: none;
  border-radius: 6rpx;
  font-size: 14px;
  font-weight: 500;
}

.test-btn:active {
  opacity: 0.8;
}

.success-btn {
  background: #22c55e;
}

.error-btn {
  background: #ef4444;
}

.warning-btn {
  background: #fb9230;
}

.info-btn {
  background: #3b82f6;
}

.loading-btn {
  background: #8b5cf6;
}

.clear-btn {
  background: #6b7280;
}

.clear-log-btn {
  width: 100%;
  padding: 12rpx 16rpx;
  background: #999;
  color: white;
  border: none;
  border-radius: 6rpx;
  font-size: 14px;
  margin-top: 12rpx;
}

.log-section {
  background: white;
  padding: 20rpx;
  border-radius: 8rpx;
}

.log-container {
  background: #f5f5f5;
  border-radius: 6rpx;
  padding: 12rpx;
  max-height: 200px;
  overflow-y: auto;
}

.log-item {
  display: flex;
  gap: 8rpx;
  padding: 4rpx 0;
  font-size: 12px;
  border-bottom: 1px solid #eee;
  word-break: break-all;
}

.log-item:last-child {
  border-bottom: none;
}

.log-time {
  color: #3b82f6;
  min-width: 80px;
  flex-shrink: 0;
}

.log-msg {
  color: #666;
  flex-grow: 1;
}
</style>
