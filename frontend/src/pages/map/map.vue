<template>
  <view class="page">
    <desktop-sidebar />
    <bottom-tab-bar />

    <!-- 头部 -->
    <view class="header">
      <text class="header-title">地图</text>
      <button class="header-btn" @click="startMapping">
        {{ isMappinging ? '暂停' : '开始' }}
      </button>
    </view>

    <!-- 进度卡片 -->
    <view v-if="isMappinging" class="progress-card">
      <view class="progress-header">
        <text class="progress-title">建图进度</text>
        <text class="progress-percent">{{ mapProgress }}%</text>
      </view>
      <view class="progress-bar">
        <view class="progress-fill" :style="{ width: mapProgress + '%' }" />
      </view>
      <view class="progress-stats">
        <view class="stat">
          <text class="stat-label">扫描面积</text>
          <text class="stat-value">{{ scannedArea }}㎡</text>
        </view>
        <view class="stat">
          <text class="stat-label">采样帧数</text>
          <text class="stat-value">{{ frameCount }}</text>
        </view>
        <view class="stat">
          <text class="stat-label">预估完成时间</text>
          <text class="stat-value">{{ estimatedTime }}</text>
        </view>
      </view>
    </view>

    <scroll-view class="content" scroll-y>
      <!-- 地图预览 -->
      <view class="section">
        <text class="section-title">地图预览</text>
        <canvas id="mapCanvas" class="map-canvas" />
      </view>

      <!-- 保存的地图列表 -->
      <view class="section">
        <text class="section-title">已保存地图</text>
        <skeleton v-if="loading" variant="list" :lines="3" />
        
        <view v-else class="maps-grid">
          <view
            v-for="map in maps"
            :key="map.id"
            class="map-item"
            @click="selectMap(map.id)"
          >
            <view class="map-preview">
              <BaseIcon name="map" :size="28" :stroke-width="1.8" aria-hidden />
            </view>
            <text class="map-name">{{ map.name }}</text>
            <text class="map-date">{{ formatDate(map.created_at) }}</text>
          </view>
        </view>

        <view v-if="maps.length === 0" class="empty-state">
          <text class="empty-text">暂无保存的地图</text>
        </view>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import Toast from '@/components/Toast.vue'
import BaseIcon from '@/components/_base/Icon.vue'

interface MapData {
  id: string
  name: string
  created_at: string
}

const toastRef = ref<InstanceType<typeof Toast>>()
const loading = ref(true)
const isMappinging = ref(false)
const maps = ref<MapData[]>([])

const mapProgress = ref(0)
const scannedArea = ref(0)
const frameCount = ref(0)
const estimatedTime = ref('--')

function formatDate(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN')
}

async function loadMaps() {
  loading.value = true
  try {
    // TODO: 调用实际 API
    maps.value = []
  } catch (e: any) {
    toastRef.value?.show({
      message: '加载地图失败',
      type: 'error',
    })
  } finally {
    loading.value = false
  }
}

function startMapping() {
  if (isMappinging.value) {
    isMappinging.value = false
    toastRef.value?.show({
      message: '已暂停建图',
      type: 'info',
    })
  } else {
    isMappinging.value = true
    mapProgress.value = 0
    toastRef.value?.show({
      message: '开始建图...',
      type: 'success',
    })
    simulateProgress()
  }
}

function simulateProgress() {
  if (!isMappinging.value) return
  
  mapProgress.value = Math.min(mapProgress.value + Math.random() * 15, 99)
  scannedArea.value = Math.round(mapProgress.value * 1.5)
  frameCount.value = Math.round(mapProgress.value * 100)
  
  const remainingPercent = 100 - mapProgress.value
  const estimatedSeconds = Math.round(remainingPercent * 30)
  const minutes = Math.floor(estimatedSeconds / 60)
  estimatedTime.value = minutes > 0 ? `${minutes}分钟` : '即将完成'
  
  setTimeout(simulateProgress, 1000)
}

function selectMap(id: string) {
  toastRef.value?.show({
    message: '地图编辑功能开发中',
    type: 'info',
  })
}

onMounted(() => {
  loadMaps()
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
  padding: 16rpx 24rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #f0f0f0;
  margin-top: 44px;
}

.header-title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
}

.header-btn {
  padding: 8rpx 16rpx;
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 8rpx;
  font-size: 24rpx;
  font-weight: bold;
  cursor: pointer;
}

.progress-card {
  background: #fff;
  padding: 24rpx;
  margin: 12rpx;
  border-radius: 12rpx;
  border-left: 4rpx solid #4361ee;
}

.progress-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16rpx;
}

.progress-title {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
}

.progress-percent {
  font-size: 24rpx;
  color: #4361ee;
  font-weight: bold;
}

.progress-bar {
  width: 100%;
  height: 8rpx;
  background: #e0e0e0;
  border-radius: 4rpx;
  overflow: hidden;
  margin-bottom: 16rpx;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #4361ee, #3a51d4);
  border-radius: 4rpx;
  transition: width 0.3s ease;
}

.progress-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
}

.stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  background: #f5f7fa;
  padding: 12rpx;
  border-radius: 8rpx;
}

.stat-label {
  font-size: 22rpx;
  color: #999;
  margin-bottom: 4rpx;
}

.stat-value {
  font-size: 24rpx;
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

.map-canvas {
  width: 100%;
  height: 300rpx;
  background: #f0f0f0;
  border-radius: 12rpx;
}

.maps-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12rpx;
}

.map-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 16rpx;
  background: #f9f9f9;
  border-radius: 12rpx;
  cursor: pointer;
  transition: all 0.2s;
}

.map-item:active {
  background: #f0f0f0;
  transform: scale(0.98);
}

.map-preview {
  width: 80rpx;
  height: 80rpx;
  background: linear-gradient(135deg, #4361ee, #3a51d4);
  border-radius: 8rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 40rpx;
  margin-bottom: 8rpx;
}

.map-name {
  font-size: 24rpx;
  font-weight: bold;
  color: #333;
  text-align: center;
  margin-bottom: 4rpx;
}

.map-date {
  font-size: 20rpx;
  color: #999;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40rpx 0;
  text-align: center;
}

.empty-text {
  font-size: 26rpx;
  color: #999;
}
</style>
