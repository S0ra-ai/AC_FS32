<template>
  <view class="page">
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <text class="page-title">设备管理</text>
        <view class="add-btn" @click="showRegister = true">
          <text class="add-icon">+</text>
        </view>
      </view>
    </view>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <view class="device-list" v-if="deviceStore.devices.length > 0">
        <view
          class="device-card"
          v-for="device in deviceStore.devices"
          :key="device.id"
          @click="goToDetail(device.id)"
        >
          <view class="device-info">
            <view class="device-name-row">
              <text class="device-name">{{ device.name }}</text>
              <view class="status-dot" :class="device.status === 'online' ? 'online' : 'offline'" />
            </view>
            <text class="device-meta">{{ getPlatformName(device.platform) }}</text>
            <text class="device-meta" v-if="device.last_heartbeat">
              最近心跳: {{ formatTime(device.last_heartbeat) }}
            </text>
          </view>
          <view class="device-stats" v-if="device.status === 'online'">
            <view class="device-stat" v-if="device.battery !== undefined">
              <text class="stat-icon">🔋</text>
              <text class="stat-text">{{ device.battery }}%</text>
            </view>
          </view>
          <text class="arrow">›</text>
        </view>
      </view>

      <view class="empty" v-else-if="!deviceStore.loading">
        <text class="empty-icon">📱</text>
        <text class="empty-text">暂无设备</text>
        <text class="empty-hint">点击右上角 + 注册新设备</text>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 注册弹窗 -->
    <view class="modal-mask" v-if="showRegister" @click="showRegister = false">
      <view class="modal-content" @click.stop>
        <text class="modal-title">注册新设备</text>
        <view class="input-group">
          <text class="input-label">设备名称</text>
          <input class="input-field" v-model="newDevice.name" placeholder="输入设备名称" />
        </view>
        <view class="input-group">
          <text class="input-label">平台类型</text>
          <view class="platform-options">
            <view
              class="platform-option"
              :class="{ active: newDevice.platform === 0 }"
              @click="newDevice.platform = 0"
            >
              <text>🧪 测试</text>
            </view>
            <view
              class="platform-option"
              :class="{ active: newDevice.platform === 1 }"
              @click="newDevice.platform = 1"
            >
              <text>🚗 小车</text>
            </view>
            <view
              class="platform-option"
              :class="{ active: newDevice.platform === 2 }"
              @click="newDevice.platform = 2"
            >
              <text>🐕 小狗</text>
            </view>
          </view>
        </view>
        <button class="register-btn" @click="handleRegister" :loading="registering">注册</button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getStatusBarHeight, getPlatformName } from '@/utils/platform'
import { useDeviceStore } from '@/store/device'

const statusBarHeight = getStatusBarHeight()
const deviceStore = useDeviceStore()
const refreshing = ref(false)
const showRegister = ref(false)
const registering = ref(false)

const newDevice = ref({ name: '', platform: 1 })

onMounted(() => {
  deviceStore.fetchDevices()
})

async function onRefresh() {
  refreshing.value = true
  await deviceStore.fetchDevices()
  refreshing.value = false
}

function goToDetail(id: string) {
  uni.navigateTo({ url: `/pages/devices/detail?id=${id}` })
}

async function handleRegister() {
  if (!newDevice.value.name.trim()) {
    uni.showToast({ title: '请输入设备名称', icon: 'none' })
    return
  }
  registering.value = true
  try {
    await deviceStore.registerDevice(newDevice.value)
    showRegister.value = false
    newDevice.value = { name: '', platform: 1 }
    uni.showToast({ title: '注册成功', icon: 'success' })
  } catch (e: any) {
    uni.showToast({ title: e.message || '注册失败', icon: 'none' })
  } finally {
    registering.value = false
  }
}

function formatTime(ts: string) {
  const d = new Date(ts)
  return `${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.header { background: #ffffff; border-bottom: 1rpx solid #eeeeee; }
.header-content {
  padding: 24rpx 32rpx;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.page-title { font-size: 36rpx; font-weight: bold; color: #1a1d23; }
.add-btn {
  width: 56rpx; height: 56rpx;
  background: #4361ee; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
}
.add-icon { color: #ffffff; font-size: 36rpx; font-weight: bold; }
.content { height: calc(100vh - 160rpx); }
.device-list { padding: 24rpx; }
.device-card {
  background: #ffffff;
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  margin-bottom: 16rpx;
  display: flex;
  align-items: center;
  box-shadow: 0 2rpx 12rpx rgba(0, 0, 0, 0.05);
}
.device-info { flex: 1; }
.device-name-row { display: flex; align-items: center; gap: 12rpx; }
.device-name { font-size: 30rpx; font-weight: 600; color: #1a1d23; }
.status-dot { width: 16rpx; height: 16rpx; border-radius: 50%; }
.status-dot.online { background: #10b981; }
.status-dot.offline { background: #d1d5db; }
.device-meta { font-size: 24rpx; color: #999999; margin-top: 6rpx; display: block; }
.device-stats { margin-right: 16rpx; }
.device-stat { display: flex; align-items: center; gap: 4rpx; }
.stat-icon { font-size: 24rpx; }
.stat-text { font-size: 24rpx; color: #666666; }
.arrow { font-size: 40rpx; color: #cccccc; }
.empty { padding: 120rpx 0; text-align: center; }
.empty-icon { font-size: 80rpx; display: block; }
.empty-text { font-size: 30rpx; color: #999999; display: block; margin-top: 16rpx; }
.empty-hint { font-size: 24rpx; color: #cccccc; display: block; margin-top: 8rpx; }
.modal-mask {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.5);
  display: flex; align-items: center; justify-content: center;
  z-index: 999;
}
.modal-content { width: 85%; background: #fff; border-radius: 24rpx; padding: 40rpx; }
.modal-title { font-size: 32rpx; font-weight: bold; margin-bottom: 28rpx; display: block; }
.input-group { margin-bottom: 24rpx; }
.input-label { font-size: 26rpx; color: #666; margin-bottom: 8rpx; display: block; }
.input-field {
  width: 100%; height: 80rpx; background: #f5f5f5;
  border-radius: 12rpx; padding: 0 20rpx; font-size: 28rpx; box-sizing: border-box;
}
.platform-options { display: flex; gap: 16rpx; }
.platform-option {
  flex: 1; padding: 20rpx; text-align: center;
  background: #f5f5f5; border-radius: 12rpx; border: 2rpx solid transparent;
}
.platform-option.active { border-color: #4361ee; background: #eef0ff; }
.register-btn {
  width: 100%; height: 84rpx; background: #4361ee;
  color: #fff; border: none; border-radius: 12rpx;
  font-size: 30rpx; line-height: 84rpx;
}
</style>
