<template>
  <view :class="['device-card', `device-card--${device.status}`]">
    <view class="device-card__header">
      <view class="device-card__title-group">
        <BaseIcon class="device-card__icon" :name="getDeviceIcon(device.platform)" :size="20" :stroke-width="2.2" aria-hidden />
        <view class="device-card__info">
          <text class="device-card__name">{{ device.name }}</text>
          <text class="device-card__id">{{ device.id }}</text>
        </view>
      </view>
      <view :class="['device-card__status', `device-card__status--${device.status}`]">
        {{ device.status === 'online' ? '在线' : '离线' }}
      </view>
    </view>

    <view class="device-card__content">
      <!-- 电量条 -->
      <view v-if="device.battery !== undefined" class="device-card__battery">
        <text class="battery-label">电量</text>
        <view class="battery-bar">
          <view class="battery-fill" :style="{ width: device.battery + '%', backgroundColor: getBatteryColor(device.battery) }" />
        </view>
        <text class="battery-value">{{ device.battery }}%</text>
      </view>

      <!-- 最后活动时间 -->
      <view class="device-card__meta">
        <text class="meta-label">最后活动</text>
        <text class="meta-value">{{ getRelativeTime(device.last_heartbeat) }}</text>
      </view>

      <!-- 设备类型 -->
      <view v-if="device.platform !== undefined" class="device-card__platform">
        <text class="platform-label">平台</text>
        <text class="platform-value">{{ getPlatformName(device.platform) }}</text>
      </view>
    </view>

    <view class="device-card__actions">
      <button class="action-btn" @click="emit('favorite')" aria-label="收藏">
        <BaseIcon name="heart" :size="16" aria-hidden />
      </button>
      <button class="action-btn" @click="emit('control')" aria-label="控制">
        <BaseIcon name="gamepad" :size="16" aria-hidden />
      </button>
      <button class="action-btn" @click="emit('detail')" aria-label="详情">
        <BaseIcon name="chevron" :size="16" aria-hidden />
      </button>
    </view>
  </view>
</template>

<script setup lang="ts">
import type { Device } from '@/api/modules/device'
import BaseIcon from '@/components/_base/Icon.vue'

export interface DeviceCardProps {
  device: Device
}

withDefaults(defineProps<DeviceCardProps>(), {})

const emit = defineEmits<{
  favorite: []
  control: []
  detail: []
}>()

function getDeviceIcon(platform: number | undefined): string {
  const icons: Record<number, string> = {
    0: 'test',
    1: 'car',
    2: 'dog',
  }
  return icons[platform ?? 1] || 'device'
}

function getPlatformName(platform: number | undefined): string {
  const names: Record<number, string> = {
    0: '测试平台',
    1: '小车',
    2: '小狗',
  }
  return names[platform ?? 1] || '未知'
}

function getBatteryColor(battery: number): string {
  if (battery >= 50) return '#22c55e'
  if (battery >= 20) return '#f59e0b'
  return '#ef4444'
}

function getRelativeTime(timestamp: string | undefined): string {
  if (!timestamp) return '无活动'
  const now = new Date().getTime()
  const time = new Date(timestamp).getTime()
  const diff = Math.floor((now - time) / 1000)

  if (diff < 60) return '刚刚'
  if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`
  if (diff < 86400) return `${Math.floor(diff / 3600)}小时前`
  return `${Math.floor(diff / 86400)}天前`
}
</script>

<style scoped>
.device-card {
  background: #fff;
  border-radius: 12rpx;
  padding: 20rpx;
  margin-bottom: 12rpx;
  border-left: 4rpx solid #ddd;
  transition: all 0.3s ease;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.05);
}

.device-card--online {
  border-left-color: #22c55e;
  background: linear-gradient(to right, rgba(34, 197, 94, 0.02), #fff);
}

.device-card--offline {
  border-left-color: #ef4444;
  opacity: 0.7;
}

.device-card:active {
  transform: translateY(1rpx);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.1);
}

.device-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16rpx;
}

.device-card__title-group {
  display: flex;
  align-items: center;
  gap: 12rpx;
  flex: 1;
}

.device-card__icon {
  font-size: 36rpx;
}

.device-card__info {
  display: flex;
  flex-direction: column;
}

.device-card__name {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
}

.device-card__id {
  font-size: 22rpx;
  color: #999;
}

.device-card__status {
  padding: 4rpx 12rpx;
  border-radius: 12rpx;
  font-size: 22rpx;
  font-weight: bold;
  white-space: nowrap;
}

.device-card__status--online {
  background: #dcfce7;
  color: #166534;
}

.device-card__status--offline {
  background: #fee2e2;
  color: #991b1b;
}

.device-card__content {
  display: flex;
  flex-direction: column;
  gap: 12rpx;
  margin-bottom: 16rpx;
  padding-bottom: 12rpx;
  border-bottom: 1px solid #f0f0f0;
}

.device-card__battery,
.device-card__meta,
.device-card__platform {
  display: flex;
  align-items: center;
  gap: 12rpx;
  font-size: 24rpx;
}

.battery-label,
.meta-label,
.platform-label {
  color: #999;
  min-width: 60rpx;
}

.battery-bar {
  flex: 1;
  height: 6rpx;
  background: #e0e0e0;
  border-radius: 3rpx;
  overflow: hidden;
}

.battery-fill {
  height: 100%;
  border-radius: 3rpx;
  transition: width 0.3s ease;
}

.battery-value,
.meta-value,
.platform-value {
  color: #333;
  font-weight: bold;
  min-width: 50rpx;
  text-align: right;
}

.device-card__actions {
  display: flex;
  gap: 8rpx;
  justify-content: flex-end;
}

.action-btn {
  padding: 8rpx 12rpx;
  border-radius: 8rpx;
  border: 1px solid #ddd;
  background: #f9f9f9;
  font-size: 24rpx;
  cursor: pointer;
  transition: all 0.2s ease;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.action-btn:active {
  background: #f0f0f0;
  border-color: #ccc;
}
</style>
