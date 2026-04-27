<template>
  <view class="fitness-dash">
    <view class="dash-grid">
      <view class="dash-card" v-for="item in cards" :key="item.label">
        <BaseIcon class="dash-icon" :name="item.icon" :size="24" :stroke-width="2.2" aria-hidden />
        <text class="dash-value">{{ item.value }}</text>
        <text class="dash-label">{{ item.label }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'

const props = defineProps<{
  totalSessions?: number
  totalReps?: number
  bestScore?: number
  avgScore?: number
}>()

const cards = computed(() => [
  { icon: 'target', value: props.totalSessions ?? 0, label: '总训练' },
  { icon: 'flame', value: props.totalReps ?? 0, label: '总次数' },
  { icon: 'trophy', value: props.bestScore ?? 0, label: '最佳' },
  { icon: 'chart', value: Math.round(props.avgScore ?? 0), label: '平均' },
])
</script>

<style scoped>
.fitness-dash { padding: 0; }
.dash-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16rpx; }
.dash-card {
  background: #fff; border-radius: 16rpx; padding: 28rpx;
  text-align: center; box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.dash-icon { display: inline-flex; color: #4361ee; }
.dash-value { font-size: 40rpx; font-weight: bold; color: #333; display: block; margin-top: 8rpx; }
.dash-label { font-size: 24rpx; color: #999; margin-top: 4rpx; display: block; }
</style>
