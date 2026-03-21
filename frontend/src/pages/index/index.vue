<template>
  <view class="page">
    <desktop-sidebar />
    <!-- 渐变头部 -->
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <view class="header-top">
          <view>
            <text class="page-title">AC_FS32</text>
            <text class="page-subtitle">智能机器人控制系统</text>
          </view>
          <tm-tag
            size="s"
            :bgColor="systemStore.connected ? 'success' : 'error'"
            icon="wifi-line"
          >{{ systemStore.connected ? '已连接' : '离线' }}</tm-tag>
        </view>
      </view>
    </view>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 系统状态概览 -->
      <view class="section">
        <view class="stat-grid">
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 28]" :shadow="2" @click="goToDevices">
            <tm-text :label="String(onlineCount)" :fontSize="40" fontWeight="bold" color="#4361ee" />
            <tm-text label="在线设备" :fontSize="24" color="#999" />
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 28]" :shadow="2">
            <tm-text :label="String(totalCount)" :fontSize="40" fontWeight="bold" color="#333" />
            <tm-text label="总设备数" :fontSize="24" color="#999" />
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 28]" :shadow="2">
            <tm-text
              :label="systemStore.connected ? '正常' : '异常'"
              :fontSize="40"
              fontWeight="bold"
              :color="systemStore.connected ? '#10b981' : '#ef4444'"
            />
            <tm-text label="系统状态" :fontSize="24" color="#999" />
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 28]" :shadow="2">
            <tm-text :label="cpuPercent + '%'" :fontSize="40" fontWeight="bold" color="#4361ee" />
            <tm-text label="CPU" :fontSize="24" color="#999" />
          </tm-sheet>
        </view>
      </view>

      <!-- 快捷操作 -->
      <view class="section">
        <tm-text label="快捷操作" :fontSize="30" fontWeight="bold" color="#333" />
        <view class="action-grid">
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToMap">
            <view class="action-inner">
              <text class="action-icon">🗺️</text>
              <tm-text label="建图" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" color="#fff5f5" @click="emergencyStop">
            <view class="action-inner">
              <text class="action-icon">🛑</text>
              <tm-text label="急停" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToConversation">
            <view class="action-inner">
              <text class="action-icon">💬</text>
              <tm-text label="对话" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToFitness">
            <view class="action-inner">
              <text class="action-icon">🏋️</text>
              <tm-text label="健身" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
        </view>
      </view>

      <!-- 性能信息 -->
      <view class="section" v-if="systemStore.connected">
        <tm-text label="系统性能" :fontSize="30" fontWeight="bold" color="#333" />
        <tm-sheet :round="4" :margin="[0]" :padding="[24, 24]" :shadow="2">
          <view class="perf-item">
            <tm-text label="内存使用" :fontSize="26" color="#666" />
            <view class="perf-bar">
              <tm-progress
                :modelValue="memPercent"
                :color="memPercent > 80 ? 'error' : 'primary'"
                bgColor="info"
                showLabel
                :size="8"
                :round="4"
              />
            </view>
          </view>
          <view class="perf-item">
            <tm-text label="运行时间" :fontSize="26" color="#666" />
            <tm-text :label="uptimeText" :fontSize="26" fontWeight="500" color="#333" />
          </view>
        </tm-sheet>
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

.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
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

.content {
  height: calc(100vh - 200rpx);
}

.section {
  padding: 24rpx 24rpx 0;
}

.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16rpx;
  margin-top: 8rpx;
}

.action-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16rpx;
  margin-top: 16rpx;
}

.action-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.action-icon {
  font-size: 44rpx;
  margin-bottom: 8rpx;
}

.perf-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16rpx;
}

.perf-item:last-child {
  margin-bottom: 0;
}

.perf-bar {
  flex: 1;
  margin: 0 16rpx;
}

@media screen and (min-width: 768px) {
  .stat-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
  }
  .quick-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}
</style>
