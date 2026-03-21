<template>
  <view class="page">
    <scroll-view scroll-y class="content">
      <!-- 设备选择 -->
      <view class="section">
        <text class="section-title">SLAM 建图</text>
        <view class="card">
          <picker :range="deviceNames" @change="onDeviceChange">
            <view class="picker-row">
              <text class="picker-label">选择设备</text>
              <text class="picker-value">{{ selectedDeviceName || '请选择' }}</text>
            </view>
          </picker>
        </view>
      </view>

      <!-- 建图控制 -->
      <view class="section">
        <view class="map-controls">
          <button
            class="control-btn start"
            @click="startMapping"
            :disabled="!selectedDevice || mapping"
          >
            {{ mapping ? '建图中...' : '🗺️ 开始建图' }}
          </button>
          <button class="control-btn stop" @click="stopMapping" :disabled="!mapping">
            ⏹️ 停止建图
          </button>
        </view>
      </view>

      <!-- 实时地图 -->
      <view class="section" v-if="mapImageUrl">
        <text class="section-title">实时地图</text>
        <image :src="mapImageUrl" mode="widthFix" class="map-image" />
      </view>

      <!-- 已保存的地图 -->
      <view class="section">
        <text class="section-title">已保存的地图</text>
        <view class="map-list" v-if="savedMaps.length > 0">
          <view class="map-item" v-for="m in savedMaps" :key="m.id">
            <view class="map-info">
              <text class="map-name">{{ m.name || m.id }}</text>
              <text class="map-date">{{ formatDate(m.created_at) }}</text>
            </view>
            <view class="map-actions">
              <text class="action-link" @click="viewMap(m)">查看</text>
              <text class="action-link danger" @click="deleteMap(m.id)">删除</text>
            </view>
          </view>
        </view>
        <view class="empty-small" v-else>
          <text class="empty-text">暂无保存的地图</text>
        </view>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useDeviceStore } from '@/store/device'
import { deviceApi } from '@/api/modules/device'
import { mapApi } from '@/api/modules/map'

const deviceStore = useDeviceStore()
const selectedDevice = ref('')
const mapping = ref(false)
const mapImageUrl = ref('')
const savedMaps = ref<any[]>([])

const deviceNames = computed(() => deviceStore.devices.map((d) => d.name))
const selectedDeviceName = computed(() => {
  const d = deviceStore.devices.find((d) => d.id === selectedDevice.value)
  return d?.name || ''
})

onMounted(async () => {
  await deviceStore.fetchDevices()
  loadSavedMaps()
})

function onDeviceChange(e: any) {
  const idx = e.detail.value
  selectedDevice.value = deviceStore.devices[idx]?.id || ''
}

async function startMapping() {
  if (!selectedDevice.value) return
  mapping.value = true
  await deviceApi.sendCommand(selectedDevice.value, { type: 'mapping', action: 'start' })
  uni.showToast({ title: '建图已启动', icon: 'success' })
}

async function stopMapping() {
  if (!selectedDevice.value) return
  mapping.value = false
  await deviceApi.sendCommand(selectedDevice.value, { type: 'mapping', action: 'stop' })
  uni.showToast({ title: '建图已停止', icon: 'success' })
  loadSavedMaps()
}

async function loadSavedMaps() {
  try {
    savedMaps.value = await mapApi.list()
  } catch (_) {}
}

function viewMap(m: any) {
  const url = mapApi.getImage(m.id)
  uni.previewImage({ urls: [url] })
}

async function deleteMap(id: string) {
  uni.showModal({
    title: '确认删除',
    content: '删除后不可恢复',
    success: async (res) => {
      if (res.confirm) {
        await mapApi.remove(id)
        savedMaps.value = savedMaps.value.filter((m) => m.id !== id)
        uni.showToast({ title: '已删除', icon: 'success' })
      }
    },
  })
}

function formatDate(ts: string) {
  if (!ts) return ''
  return new Date(ts).toLocaleDateString()
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.content { height: 100vh; }
.section { padding: 24rpx 24rpx 0; }
.section-title { font-size: 30rpx; font-weight: bold; color: #333; margin-bottom: 16rpx; display: block; }
.card { background: #fff; border-radius: 16rpx; padding: 24rpx; box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05); }
.picker-row { display: flex; justify-content: space-between; align-items: center; }
.picker-label { font-size: 28rpx; color: #333; }
.picker-value { font-size: 28rpx; color: #4361ee; }
.map-controls { display: flex; gap: 16rpx; }
.control-btn {
  flex: 1; height: 88rpx; border: none; border-radius: 16rpx;
  font-size: 28rpx; font-weight: 500; line-height: 88rpx;
}
.control-btn.start { background: #4361ee; color: #fff; }
.control-btn.stop { background: #ef4444; color: #fff; }
.control-btn[disabled] { opacity: 0.4; }
.map-image { width: 100%; border-radius: 16rpx; }
.map-list { display: flex; flex-direction: column; gap: 12rpx; }
.map-item {
  background: #fff; border-radius: 12rpx; padding: 20rpx 24rpx;
  display: flex; justify-content: space-between; align-items: center;
}
.map-name { font-size: 28rpx; color: #333; display: block; }
.map-date { font-size: 22rpx; color: #999; display: block; margin-top: 4rpx; }
.map-actions { display: flex; gap: 20rpx; }
.action-link { font-size: 26rpx; color: #4361ee; }
.action-link.danger { color: #ef4444; }
.empty-small { padding: 40rpx 0; text-align: center; }
.empty-text { font-size: 26rpx; color: #999; }
</style>
