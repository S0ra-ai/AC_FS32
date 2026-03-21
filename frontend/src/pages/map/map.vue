<template>
  <tm-sheet :margin="[0, 0]" :padding="[0, 0]" color="grey-5">
    <scroll-view scroll-y class="content">
      <!-- 设备选择 -->
      <view class="section">
        <tm-text label="SLAM 建图" :fontSize="30" fontWeight="bold" />
        <tm-sheet :round="4" :margin="[0, 16]" :padding="[0, 0]" :shadow="2">
          <picker :range="deviceNames" @change="onDeviceChange">
            <tm-cell
              title="选择设备"
              :desc="selectedDeviceName || '请选择'"
              :showBottomBorder="false"
            />
          </picker>
        </tm-sheet>
      </view>

      <!-- 建图控制 -->
      <view class="section">
        <view class="map-controls">
          <tm-button
            :label="mapping ? '建图中...' : '🗺️ 开始建图'"
            block
            :disabled="!selectedDevice || mapping"
            :loading="mapping"
            @click="startMapping"
            size="large"
            :round="4"
          />
          <tm-button
            label="⏹️ 停止建图"
            block
            bgColor="red"
            fontColor="white"
            :disabled="!mapping"
            @click="stopMapping"
            size="large"
            :round="4"
          />
        </view>
      </view>

      <!-- 实时地图 -->
      <view class="section" v-if="mapImageUrl">
        <tm-text label="实时地图" :fontSize="30" fontWeight="bold" />
        <tm-sheet :round="4" :margin="[0, 16]" :padding="[24, 24]" :shadow="2">
          <tm-image :src="mapImageUrl" :width="650" :height="400" :round="4" />
        </tm-sheet>
      </view>

      <!-- 已保存的地图 -->
      <view class="section">
        <tm-text label="已保存的地图" :fontSize="30" fontWeight="bold" />
        <tm-sheet
          v-if="savedMaps.length > 0"
          :round="4"
          :margin="[0, 16]"
          :padding="[0, 0]"
          :shadow="2"
        >
          <tm-cell
            v-for="m in savedMaps"
            :key="m.id"
            :title="m.name || m.id"
            :label="formatDate(m.created_at)"
            :showBottomBorder="true"
          >
            <template #right>
              <view class="map-actions">
                <tm-text label="查看" color="primary" @click="viewMap(m)" />
                <tm-text label="删除" color="red" @click="deleteMap(m.id)" />
              </view>
            </template>
          </tm-cell>
        </tm-sheet>
        <view v-else class="empty-state">
          <tm-text label="暂无保存的地图" color="grey" />
        </view>
      </view>

      <view style="height: 40rpx" />
    </scroll-view>
  </tm-sheet>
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
.content { height: 100vh; }
.section { padding: 24rpx 24rpx 0; }
.map-controls { display: flex; gap: 16rpx; }
.map-actions { display: flex; gap: 24rpx; align-items: center; }
.empty-state { padding: 40rpx 0; text-align: center; }
</style>
