<template>
  <view class="device-group">
    <view v-if="devices.length > 0" class="group-header">
      <text class="group-title">{{ title }}</text>
      <text class="group-count">{{ devices.length }}</text>
    </view>
    <view v-for="device in devices" :key="device.id" class="group-item">
      <device-card
        :device="device"
        @favorite="emit('favorite', device.id)"
        @control="emit('control', device.id)"
        @detail="emit('detail', device.id)"
      />
    </view>
  </view>
</template>

<script setup lang="ts">
import type { Device } from '@/api/modules/device'

export interface DeviceGroupProps {
  title: string
  devices: Device[]
}

withDefaults(defineProps<DeviceGroupProps>(), {})

const emit = defineEmits<{
  favorite: [id: string]
  control: [id: string]
  detail: [id: string]
}>()
</script>

<style scoped>
.device-group {
  margin-bottom: 0;
}

.group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 24rpx;
  background: #f9f9f9;
  border-bottom: 1px solid #f0f0f0;
  margin-top: 12rpx;
}

.group-title {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
}

.group-count {
  padding: 4rpx 12rpx;
  background: #e8e8ff;
  color: #4361ee;
  border-radius: 12rpx;
  font-size: 22rpx;
  font-weight: bold;
}

.group-item {
  padding: 0 12rpx;
}
</style>
