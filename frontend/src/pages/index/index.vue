<template>
  <view class="page">
    <desktop-sidebar />
    <bottom-tab-bar />

    <!-- 头部区域 -->
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <view>
          <text class="header-title">Today</text>
          <text class="header-subtitle">AC_FS32 intelligent robot control</text>
        </view>
        <view
          :class="[
            'status-badge',
            systemStore.connected ? 'status-badge--online' : 'status-badge--offline',
          ]"
        >
          <text>{{ systemStore.connected ? '已连接' : '离线' }}</text>
        </view>
      </view>
    </view>

    <!-- 主内容区 -->
    <scroll-view
      class="content"
      scroll-y
      @refresherrefresh="onRefresh"
      :refresher-triggered="refreshing"
      refresher-enabled
    >
      <!-- 统计卡片 -->
      <view class="section">
        <view class="stats-grid">
          <stats-card
            icon="flame"
            label="运动总时长"
            :value="stats.week_exercise_time || 0"
            unit="分钟"
            color="coral"
            :clickable="true"
            @click="goToFitness"
          />
          <stats-card
            icon="medal"
            label="获得勋章"
            :value="stats.badge_count || 0"
            unit="枚"
            color="gold"
          />
          <stats-card
            icon="trending-up"
            label="任务完成率"
            :value="stats.completion_rate || 0"
            unit="%"
            color="teal"
          />
          <stats-card
            icon="dumbbell"
            label="本周运动"
            :value="stats.week_sessions || 0"
            unit="次"
            color="purple"
            :clickable="true"
            @click="goToFitness"
          />
        </view>
      </view>

      <!-- 快捷操作 -->
      <view class="section">
        <text class="section-title">快捷操作</text>
        <view class="action-grid">
          <view class="action-card" @click="goToMap">
            <BaseIcon class="action-icon" name="map" :size="28" :stroke-width="2.2" aria-hidden />
            <text class="action-label">建图</text>
          </view>
          <view class="action-card action-card--danger" @click="emergencyStop">
            <BaseIcon class="action-icon" name="siren" :size="28" :stroke-width="2.2" aria-hidden />
            <text class="action-label">急停</text>
          </view>
          <view class="action-card" @click="goToConversation">
            <BaseIcon class="action-icon" name="message" :size="28" :stroke-width="2.2" aria-hidden />
            <text class="action-label">对话</text>
          </view>
          <view class="action-card" @click="goToDevices">
            <BaseIcon class="action-icon" name="device" :size="28" :stroke-width="2.2" aria-hidden />
            <text class="action-label">设备</text>
          </view>
        </view>
      </view>

      <!-- 趋势图 -->
      <view class="section">
        <text class="section-title">本周运动趋势</text>
        <trend-chart
          type="line"
          :data="weekTrendData"
          :loading="loading"
        />
      </view>

      <!-- 设备状态 -->
      <view class="section">
        <text class="section-title">设备状态</text>
        <skeleton :loading="loading" variant="card" :lines="3" v-if="loading">
          <view />
        </skeleton>
        <view v-else class="device-status">
          <view v-if="devices.length === 0" class="device-status--empty">
            <text class="empty-text">暂无设备</text>
          </view>
          <view v-for="device in devices" v-else :key="device.id" class="device-item">
            <view class="device-item__info">
              <text class="device-item__name">{{ device.name }}</text>
              <text
                :class="[
                  'device-item__status',
                  `device-item__status--${device.status}`,
                ]"
              >
                {{ device.status === 'online' ? '在线' : '离线' }}
              </text>
            </view>
            <view v-if="device.battery !== undefined" class="device-item__battery">
              <view class="battery-bar">
                <view
                  class="battery-fill"
                  :style="{ width: device.battery + '%', backgroundColor: getBatteryColor(device.battery) }"
                />
              </view>
              <text class="battery-text">{{ device.battery }}%</text>
            </view>
          </view>
        </view>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <!-- Toast 提示 -->
    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { useDeviceStore } from '@/store/device'
import { useSystemStore } from '@/store/system'
import { statsApi } from '@/api/modules/stats'
import Toast from '@/components/Toast.vue'
import BaseIcon from '@/components/_base/Icon.vue'

const statusBarHeight = getStatusBarHeight()
const deviceStore = useDeviceStore()
const systemStore = useSystemStore()
const toastRef = ref<InstanceType<typeof Toast>>()

const loading = ref(true)
const refreshing = ref(false)

const stats = reactive({
  week_exercise_time: 0,
  badge_count: 0,
  completion_rate: 0,
  week_sessions: 0,
})

const weekTrendData = ref<Array<{ label: string; value: number }>>([])
const devices = computed(() => deviceStore.devices)

function getBatteryColor(battery: number): string {
  if (battery >= 50) return '#22c55e'
  if (battery >= 20) return '#f59e0b'
  return '#ef4444'
}

async function loadStats() {
  loading.value = true
  try {
    // 加载统计数据
    const statsRes = await statsApi.getUserStats()
    if (statsRes && statsRes.data) {
      Object.assign(stats, statsRes.data)
    }

    // 加载周运动趋势
    const weekRes = await statsApi.getWeekExercise()
    if (weekRes && weekRes.data) {
      const data = Array.isArray(weekRes.data) ? weekRes.data : (weekRes as any)
      weekTrendData.value = data.map((item: any) => ({
        label: new Date(item.date).toLocaleDateString('zh-CN', { weekday: 'short' }),
        value: item.duration || 0,
      }))
    }

    // 加载设备列表
    await deviceStore.fetchDevices()
  } catch (e: any) {
    console.error('[HomePage] loadStats failed:', e)
    toastRef.value?.show({
      message: '加载数据失败',
      type: 'error',
    })
  } finally {
    loading.value = false
  }
}

async function onRefresh() {
  refreshing.value = true
  await loadStats()
  refreshing.value = false
  toastRef.value?.show({
    message: '已更新',
    type: 'success',
    duration: 1000,
  })
}

function emergencyStop() {
  uni.showModal({
    title: '紧急停止',
    content: '确定要执行紧急停止吗？',
    confirmText: '确定',
    cancelText: '取消',
    success(res) {
      if (res.confirm) {
        toastRef.value?.show({
          message: '正在执行紧急停止...',
          type: 'warning',
        })
      }
    },
  })
}

function goToMap() {
  uni.navigateTo({ url: '/pages/map/map' })
}

function goToConversation() {
  uni.switchTab({ url: '/pages/conversation/conversation' })
}

function goToFitness() {
  uni.switchTab({ url: '/pages/tasks/tasks' })
}

function goToDevices() {
  uni.switchTab({ url: '/pages/devices/devices' })
}

onMounted(() => {
  loadStats()
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #f5f7fa;
}

.header {
  background: linear-gradient(135deg, #4361ee 0%, #3a51d4 100%);
  color: #fff;
  padding: 24rpx;
  padding-bottom: 32rpx;
}

.header-content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-left: 200px;
}

.header-title {
  display: block;
  font-size: 40rpx;
  font-weight: bold;
  margin-bottom: 8rpx;
}

.header-subtitle {
  display: block;
  font-size: 26rpx;
  opacity: 0.9;
}

.status-badge {
  padding: 8rpx 16rpx;
  border-radius: 20rpx;
  font-size: 24rpx;
  font-weight: bold;
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.status-badge--online {
  background: rgba(34, 197, 94, 0.3);
}

.status-badge--offline {
  background: rgba(239, 68, 68, 0.3);
}

.content {
  flex: 1;
  overflow-y: auto;
}

.section {
  padding: 24rpx;
  margin-bottom: 0;
}

.section-title {
  display: block;
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 20rpx;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16rpx;
}

.action-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12rpx;
}

.action-card {
  background: #fff;
  border-radius: 12rpx;
  padding: 24rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
  cursor: pointer;
}

.action-card:active {
  transform: scale(0.95);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
}

.action-card--danger {
  background: #fff5f5;
}

.action-icon {
  font-size: 40rpx;
  margin-bottom: 8rpx;
}

.action-label {
  font-size: 24rpx;
  color: #666;
  font-weight: bold;
}

.device-status {
  background: #fff;
  border-radius: 12rpx;
  padding: 0;
  overflow: hidden;
}

.device-status--empty {
  padding: 40rpx 24rpx;
  text-align: center;
}

.empty-text {
  display: block;
  font-size: 26rpx;
  color: #999;
}

.device-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 24rpx;
  border-bottom: 1px solid #f0f0f0;
}

.device-item:last-child {
  border-bottom: none;
}

.device-item__info {
  display: flex;
  align-items: center;
  gap: 12rpx;
}

.device-item__name {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
}

.device-item__status {
  display: inline-block;
  padding: 4rpx 12rpx;
  border-radius: 12rpx;
  font-size: 22rpx;
  font-weight: bold;
}

.device-item__status--online {
  background: #dcfce7;
  color: #166534;
}

.device-item__status--offline {
  background: #fee2e2;
  color: #991b1b;
}

.device-item__battery {
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.battery-bar {
  width: 80rpx;
  height: 8rpx;
  background: #e0e0e0;
  border-radius: 4rpx;
  overflow: hidden;
}

.battery-fill {
  height: 100%;
  border-radius: 4rpx;
  transition: all 0.3s ease;
}

.battery-text {
  font-size: 22rpx;
  color: #666;
  min-width: 50rpx;
  text-align: right;
}

/* 响应式布局 */
@media (min-width: 768px) {
  .header-content {
    margin-left: 0;
  }

  .stats-grid {
    grid-template-columns: repeat(4, 1fr);
  }

  .action-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}

@media (max-width: 576px) {
  .header {
    padding-left: 0;
    padding-right: 0;
  }

  .header-content {
    padding: 0 24rpx;
  }

  .stats-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .action-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .section {
    padding: 16rpx;
  }
}
</style>
