<template>
  <view class="error-state">
    <tm-icon v-if="icon" :name="icon" :size="iconSize" color="#cccccc" />
    <tm-text v-if="title" :label="title" :fontSize="30" color="#999" _style="margin-top: 24rpx;" />
    <tm-text v-if="subtitle" :label="subtitle" :fontSize="24" color="#ccc" _style="margin-top: 8rpx;" />
    <view v-if="actionText" style="margin-top: 32rpx;">
      <tm-button size="s" skin="outlined" @click="$emit('action')">{{ actionText }}</tm-button>
    </view>
  </view>
</template>

<script setup lang="ts">
defineProps<{
  icon?: string
  iconSize?: number
  title?: string
  subtitle?: string
  actionText?: string
}>()

defineEmits<{
  action: []
}>()
</script>

<style scoped>
.error-state {
  padding: 80rpx 40rpx;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}
</style>
