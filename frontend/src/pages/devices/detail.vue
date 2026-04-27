<template>
  <view class="page">
    <desktop-sidebar />

    <!-- 头部 -->
    <view class="header">
      <button class="back-btn" @click="goBack">← 返回</button>
      <text class="header-title">{{ device?.name || '设备详情' }}</text>
      <view style="width: 44px" />
    </view>

    <scroll-view class="content" scroll-y>
      <skeleton v-if="loading" variant="card" :lines="10" />

      <view v-else-if="device">
        <!-- 摄像头 -->
        <view class="section">
          <text class="section-title">摄像头</text>
          <view class="camera-container">
            <image
              :src="cameraUrl"
              class="camera-feed"
              @load="onCameraLoad"
              @error="onCameraError"
            />
            <view v-if="!cameraLoaded" class="camera-loading">
              <text>加载中...</text>
            </view>
            <view class="camera-controls">
              <button @click="toggleFullscreen">全屏</button>
              <button class="icon-button" @click="startRecording">
                <BaseIcon name="video" :size="16" aria-hidden />
                <text>录制</text>
              </button>
            </view>
          </view>
        </view>

        <!-- 实时数据 -->
        <view class="section">
          <text class="section-title">实时数据</text>
          <view class="data-grid">
            <view class="data-card">
              <text class="data-label">电量</text>
              <text class="data-value">{{ device.battery || '--' }}%</text>
            </view>
            <view class="data-card">
              <text class="data-label">CPU温度</text>
              <text class="data-value">{{ device.cpu_temp || '--' }}°C</text>
            </view>
            <view class="data-card">
              <text class="data-label">信号</text>
              <text class="data-value">{{ signalStrength }}</text>
            </view>
            <view class="data-card">
              <text class="data-label">延迟</text>
              <text class="data-value">{{ latency || '--' }}ms</text>
            </view>
          </view>
        </view>

        <!-- 控制面板 -->
        <view class="section">
          <text class="section-title">控制面板</text>
          <control-pad :device-id="deviceId" />
        </view>
      </view>

      <view v-else class="empty-state">
        <BaseIcon class="empty-icon" name="device" :size="32" :stroke-width="1.8" aria-hidden />
        <text class="empty-text">设备未找到</text>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useDeviceStore } from '@/store/device'
import { deviceApi } from '@/api/modules/device'
import Toast from '@/components/Toast.vue'
import BaseIcon from '@/components/_base/Icon.vue'

const deviceStore = useDeviceStore()
const toastRef = ref<InstanceType<typeof Toast>>()

const deviceId = computed(() => {
  const pages = getCurrentPages()
  if (pages.length > 0) {
    const route = (pages[pages.length - 1] as any).$route
    return route?.query?.id || route?.params?.id
  }
  return ''
})

const device = computed(() => deviceStore.currentDevice)
const loading = ref(true)
const cameraLoaded = ref(false)
const signalStrength = ref('5/5')
const latency = ref(0)

const cameraUrl = computed(() => {
  if (!deviceId.value) return ''
  return deviceApi.getCameraStreamUrl(deviceId.value)
})

async function loadDevice() {
  if (!deviceId.value) return
  loading.value = true
  try {
    await deviceStore.fetchDevice(deviceId.value)
  } catch (e: any) {
    toastRef.value?.show({
      message: '加载设备失败',
      type: 'error',
    })
  } finally {
    loading.value = false
  }
}

function onCameraLoad() {
  cameraLoaded.value = true
}

function onCameraError() {
  cameraLoaded.value = false
  toastRef.value?.show({
    message: '摄像头加载失败',
    type: 'error',
  })
}

function toggleFullscreen() {
  toastRef.value?.show({
    message: '全屏功能开发中',
    type: 'info',
  })
}

function startRecording() {
  toastRef.value?.show({
    message: '录制功能开发中',
    type: 'info',
  })
}

function goBack() {
  uni.navigateBack()
}

onMounted(() => {
  loadDevice()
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
  background: #fff;
  padding: 12rpx 24rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #f0f0f0;
  margin-top: 44px;
  height: 60px;
}

.back-btn {
  padding: 8rpx 12rpx;
  background: transparent;
  border: none;
  font-size: 28rpx;
  cursor: pointer;
  color: #333;
}

.header-title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
}

.content {
  flex: 1;
  overflow-y: auto;
}

.section {
  padding: 24rpx;
  background: #fff;
  margin-bottom: 12rpx;
}

.section-title {
  display: block;
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 16rpx;
}

.camera-container {
  position: relative;
  width: 100%;
  background: #000;
  border-radius: 12rpx;
  overflow: hidden;
}

.camera-feed {
  width: 100%;
  height: 300rpx;
  display: block;
}

.camera-loading {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.5);
  color: #fff;
}

.camera-controls {
  display: flex;
  gap: 8rpx;
  padding: 12rpx;
  background: rgba(0, 0, 0, 0.3);
  justify-content: flex-end;
}

.camera-controls button {
  padding: 8rpx 16rpx;
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 6rpx;
  font-size: 24rpx;
  cursor: pointer;
}

.icon-button {
  display: inline-flex;
  align-items: center;
  gap: 6rpx;
  justify-content: center;
}

.data-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12rpx;
}

.data-card {
  background: #f5f7fa;
  padding: 16rpx;
  border-radius: 8rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.data-label {
  font-size: 22rpx;
  color: #999;
  margin-bottom: 4rpx;
}

.data-value {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80rpx 40rpx;
  text-align: center;
}

.empty-icon {
  margin-bottom: 16rpx;
  color: #999;
}

.empty-text {
  font-size: 28rpx;
  color: #999;
}
</style>
