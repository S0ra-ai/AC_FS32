<template>
  <view class="fitness-dash">
    <view class="dash-grid">
      <view class="dash-card" v-for="item in cards" :key="item.label">
        <text class="dash-icon">{{ item.icon }}</text>
        <text class="dash-value">{{ item.value }}</text>
        <text class="dash-label">{{ item.label }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  totalSessions?: number
  totalReps?: number
  bestScore?: number
  avgScore?: number
}>()

const cards = computed(() => [
  { icon: '🎯', value: props.totalSessions ?? 0, label: '总训练' },
  { icon: '🔥', value: props.totalReps ?? 0, label: '总次数' },
  { icon: '🏆', value: props.bestScore ?? 0, label: '最佳' },
  { icon: '📊', value: Math.round(props.avgScore ?? 0), label: '平均' },
])
</script>

<style scoped>
.fitness-dash { padding: 0; }
.dash-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16rpx; }
.dash-card {
  background: #fff; border-radius: 16rpx; padding: 28rpx;
  text-align: center; box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.dash-icon { font-size: 36rpx; display: block; }
.dash-value { font-size: 40rpx; font-weight: bold; color: #333; display: block; margin-top: 8rpx; }
.dash-label { font-size: 24rpx; color: #999; margin-top: 4rpx; display: block; }
</style>
