<template>
  <view class="error-page">
    <view class="error-content">
      <tm-text label="404" :fontSize="120" color="primary" _style="font-weight: bold;" />
      <tm-text label="页面未找到" :fontSize="32" color="#666" _style="margin-top: 16rpx;" />
      <tm-text label="您访问的页面不存在或已被移除" :fontSize="26" color="#999" _style="margin-top: 12rpx;" />
      <view style="margin-top: 48rpx;">
        <tm-button @click="goHome" round="44">返回首页</tm-button>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
function goHome() {
  uni.switchTab({ url: '/pages/index/index' })
}
</script>

<style scoped>
.error-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f5f5f5;
}
.error-content {
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}
</style>
