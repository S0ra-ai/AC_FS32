<template>
  <view class="page">
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <view class="header-top">
          <view>
            <text class="page-title">AC_FS32</text>
            <text class="page-subtitle">智能机器人控制系统</text>
          </view>
          <view class="conn-badge" :class="systemStore.connected ? 'online' : 'offline'">
            <view class="conn-dot" />
            <text class="conn-text">{{ systemStore.connected ? '已连接' : '离线' }}</text>
          </view>
        </view>
      </view>
    </view>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 系统状态概览 -->
      <view class="section">
        <view class="stat-grid">
          <view class="stat-card" @click="goToDevices">
            <text class="stat-value text-primary">{{ onlineCount }}</text>
            <text class="stat-label">在线设备</text>
          </view>
          <view class="stat-card">
            <text class="stat-value">{{ totalCount }}</text>
            <text class="stat-label">总设备数</text>
          </view>
          <view class="stat-card">
            <text class="stat-value" :class="systemStore.connected ? 'text-success' : 'text-danger'">
              {{ systemStore.connected ? '正常' : '异常' }}
            </text>
            <text class="stat-label">系统状态</text>
          </view>
          <view class="stat-card">
            <text class="stat-value text-primary">{{ cpuPercent }}%</text>
            <text class="stat-label">CPU</text>
          </view>
        </view>
      </view>

      <!-- 快捷操作 -->
      <view class="section">
        <text class="section-title">快捷操作</text>
        <view class="action-grid">
          <view class="action-btn" @click="goToMap">
            <text class="action-icon">🗺️</text>
            <text class="action-text">建图</text>
          </view>
          <view class="action-btn danger" @click="emergencyStop">
            <text class="action-icon">🛑</text>
            <text class="action-text">急停</text>
          </view>
          <view class="action-btn" @click="goToConversation">
            <text class="action-icon">💬</text>
            <text class="action-text">对话</text>
          </view>
          <view class="action-btn" @click="goToFitness">
            <text class="action-icon">🏋️</text>
            <text class="action-text">健身</text>
          </view>
        </view>
      </view>

      <!-- 性能信息 -->
      <view class="section" v-if="systemStore.connected">
        <text class="section-title">系统性能</text>
        <view class="card">
          <view class="perf-item">
            <text class="perf-label">内存使用</text>
            <view class="progress-bar">
              <view class="progress-fill" :style="{ width: memPercent + '%' }"
                :class="memPercent > 80 ? 'bg-danger' : 'bg-primary'" />
            </view>
            <text class="perf-value">{{ memPercent }}%</text>
          </view>
          <view class="perf-item">
            <text class="perf-label">运行时间</text>
            <text class="perf-value">{{ uptimeText }}</text>
          </view>
        </view>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { useDeviceStore } from '@/store/device'
import { useSystemStore } from '@/store/system'

const statusBarHeight = getStatusBarHeight()
const deviceStore = useDeviceStore()
const systemStore = useSystemStore()
const refreshing = ref(false)

const onlineCount = computed(() => deviceStore.devices.filter((d) => d.status === 'online').length)
const totalCount = computed(() => deviceStore.devices.length)
const cpuPercent = computed(() => Math.round(systemStore.performance.cpu_percent || 0))
const memPercent = computed(() => Math.round(systemStore.performance.memory_percent || 0))
const uptimeSeconds = computed(() => Math.round(systemStore.performance.uptime_seconds || 0))

const uptimeText = computed(() => {
  const s = uptimeSeconds.value
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h}h ${m}m` : `${m}m`
})

onMounted(async () => {
  await loadData()
})

async function loadData() {
  try {
    await Promise.all([deviceStore.fetchDevices(), systemStore.fetchAll()])
  } catch (_) {}
}

async function onRefresh() {
  refreshing.value = true
  await loadData()
  refreshing.value = false
}

function goToDevices() { uni.switchTab({ url: '/pages/devices/devices' }) }
function goToMap() { uni.navigateTo({ url: '/pages/map/map' }) }
function goToConversation() { uni.switchTab({ url: '/pages/conversation/conversation' }) }
function goToFitness() { uni.switchTab({ url: '/pages/fitness/fitness' }) }
function emergencyStop() {
  uni.showModal({
    title: '确认急停',
    content: '将立即停止所有电机运动',
    success: async (res) => {
      if (res.confirm) {
        try {
          const { systemApi } = await import('@/api/modules/system')
          await systemApi.shutdown({ graceful: true })
          uni.showToast({ title: '急停指令已发送', icon: 'success' })
        } catch (_) {
          uni.showToast({ title: '发送失败', icon: 'none' })
        }
      }
    },
  })
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  background: #f5f5f5;
}

.header {
  background: linear-gradient(135deg, #4361ee 0%, #6b83f2 100%);
  padding-bottom: 32rpx;
}

.header-content {
  padding: 24rpx 32rpx;
}

.page-title {
  font-size: 40rpx;
  font-weight: bold;
  color: #ffffff;
}

.page-subtitle {
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.8);
  margin-top: 4rpx;
  display: block;
}

.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.conn-badge {
  display: flex;
  align-items: center;
  gap: 8rpx;
  padding: 8rpx 16rpx;
  border-radius: 20rpx;
  margin-top: 4rpx;
}

.conn-badge.online {
  background: rgba(16, 185, 129, 0.2);
}

.conn-badge.offline {
  background: rgba(239, 68, 68, 0.2);
}

.conn-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
}

.conn-badge.online .conn-dot {
  background: #10b981;
}

.conn-badge.offline .conn-dot {
  background: #ef4444;
}

.conn-text {
  font-size: 22rpx;
  color: rgba(255, 255, 255, 0.9);
}

.content {
  height: calc(100vh - 200rpx);
}

.section {
  padding: 24rpx 24rpx 0;
}

.section-title {
  font-size: 30rpx;
  font-weight: bold;
  color: #333333;
  margin-bottom: 16rpx;
  display: block;
}

.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16rpx;
}

.stat-card {
  background: #ffffff;
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  text-align: center;
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.05);
}

.stat-value {
  font-size: 40rpx;
  font-weight: bold;
  display: block;
}

.stat-label {
  font-size: 24rpx;
  color: #999999;
  margin-top: 8rpx;
  display: block;
}

.action-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16rpx;
}

.action-btn {
  background: #ffffff;
  border-radius: 16rpx;
  padding: 24rpx 0;
  text-align: center;
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.05);
}

.action-btn.danger {
  background: #fff5f5;
}

.action-icon {
  font-size: 44rpx;
  display: block;
}

.action-text {
  font-size: 24rpx;
  color: #666666;
  margin-top: 8rpx;
  display: block;
}

.card {
  background: #ffffff;
  border-radius: 16rpx;
  padding: 24rpx;
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.05);
}

.perf-item {
  display: flex;
  align-items: center;
  margin-bottom: 16rpx;
}

.perf-item:last-child {
  margin-bottom: 0;
}

.perf-label {
  font-size: 26rpx;
  color: #666666;
  width: 160rpx;
}

.progress-bar {
  flex: 1;
  height: 16rpx;
  background: #f0f0f0;
  border-radius: 8rpx;
  overflow: hidden;
  margin: 0 16rpx;
}

.progress-fill {
  height: 100%;
  border-radius: 8rpx;
  transition: width 0.3s;
}

.bg-primary {
  background: #4361ee;
}

.bg-danger {
  background: #ef4444;
}

.perf-value {
  font-size: 26rpx;
  color: #333333;
  font-weight: 500;
  min-width: 80rpx;
  text-align: right;
}

.text-primary { color: #4361ee; }
.text-success { color: #10b981; }
.text-danger { color: #ef4444; }
</style>
