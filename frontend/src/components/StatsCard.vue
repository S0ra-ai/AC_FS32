<template>
  <view :class="['stats-card', `stats-card--${color}`]" @click="handleClick">
    <view class="stats-card__icon">
      <BaseIcon :name="icon" :size="28" :stroke-width="2.2" aria-hidden />
    </view>
    <view class="stats-card__content">
      <view class="stats-card__value">{{ value }}</view>
      <view class="stats-card__unit">{{ unit }}</view>
      <view class="stats-card__label">{{ label }}</view>
    </view>
    <view v-if="trend" :class="['stats-card__trend', trend > 0 ? 'up' : 'down']">
      {{ trend > 0 ? '↑' : '↓' }} {{ Math.abs(trend) }}%
    </view>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from '@/components/_base/Icon.vue'

export interface StatsCardProps {
  icon: string
  label: string
  value: string | number
  unit?: string
  color?: 'coral' | 'gold' | 'teal' | 'purple'
  trend?: number
  clickable?: boolean
}

withDefaults(defineProps<StatsCardProps>(), {
  unit: '',
  color: 'coral',
  clickable: false,
})

const emit = defineEmits<{ click: [] }>()

function handleClick() {
  emit('click')
}
</script>

<style scoped>
.stats-card {
  padding: 24rpx;
  border-radius: 12rpx;
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: space-between;
  min-height: 200rpx;
  cursor: pointer;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;
}

.stats-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  opacity: 0;
  transition: opacity 0.3s ease;
}

.stats-card:active::before {
  opacity: 0.1;
  background: rgba(0, 0, 0, 0.1);
}

.stats-card--coral {
  background: linear-gradient(135deg, #ff6b6b 0%, #ff8787 100%);
}

.stats-card--gold {
  background: linear-gradient(135deg, #ffd93d 0%, #ffed4e 100%);
  color: #333;
}

.stats-card--teal {
  background: linear-gradient(135deg, #1dd1a1 0%, #34e7e4 100%);
}

.stats-card--purple {
  background: linear-gradient(135deg, #a29bfe 0%, #6c5ce7 100%);
}

.stats-card__icon {
  font-size: 56rpx;
  margin-bottom: 12rpx;
}

.stats-card__content {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
  justify-content: center;
}

.stats-card__value {
  font-size: 48rpx;
  font-weight: bold;
  line-height: 1;
}

.stats-card__unit {
  font-size: 24rpx;
  opacity: 0.8;
  margin-top: 4rpx;
}

.stats-card__label {
  font-size: 24rpx;
  opacity: 0.9;
  margin-top: 12rpx;
  text-align: center;
}

.stats-card__trend {
  position: absolute;
  top: 12rpx;
  right: 12rpx;
  font-size: 20rpx;
  font-weight: bold;
  padding: 4rpx 8rpx;
  border-radius: 4rpx;
  background: rgba(0, 0, 0, 0.1);
}

.stats-card__trend.up {
  color: #ff6b6b;
}

.stats-card__trend.down {
  color: #74b9ff;
}

@media (max-width: 768px) {
  .stats-card {
    min-height: 160rpx;
    padding: 20rpx;
  }

  .stats-card__icon {
    font-size: 40rpx;
    margin-bottom: 8rpx;
  }

  .stats-card__value {
    font-size: 36rpx;
  }
}
</style>
