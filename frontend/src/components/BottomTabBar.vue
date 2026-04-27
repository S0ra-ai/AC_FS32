<template>
  <view class="bottom-tab-bar">
    <view class="tab-bar__container">
      <view
        v-for="item in tabs"
        :key="item.path"
        :class="['tab-item', { 'tab-item--active': isActive(item.path) }]"
        @click="navigateTo(item.path)"
      >
        <view class="tab-item__icon">
          <BaseIcon :name="item.icon" :size="22" :stroke-width="2.2" aria-hidden />
          <view v-if="item.badge" class="tab-item__badge">{{ item.badge }}</view>
        </view>
        <text class="tab-item__label">{{ item.label }}</text>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'

interface TabItem {
  path: string
  label: string
  icon: string
  badge?: number
}

const tabs: TabItem[] = [
  { path: '/pages/index/index', label: '首页', icon: 'home' },
  { path: '/pages/devices/devices', label: '设备', icon: 'device' },
  { path: '/pages/map/map', label: '地图', icon: 'map' },
  { path: '/pages/conversation/conversation', label: '对话', icon: 'message' },
  { path: '/pages/fitness/fitness', label: '任务', icon: 'check' },
  { path: '/pages/settings/settings', label: '我的', icon: 'settings' },
]

const currentPath = ref('')

onMounted(() => {
  const pages = getCurrentPages()
  if (pages.length > 0) {
    const current = pages[pages.length - 1]
    currentPath.value = `/${current.$page.route}`
  }
})

function isActive(path: string): boolean {
  return currentPath.value.includes(path.replace('/pages/', '').replace('/index', ''))
}

function navigateTo(path: string) {
  if (isActive(path)) return
  uni.switchTab({ url: path })
  currentPath.value = path
}
</script>

<style scoped>
.bottom-tab-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: #fff;
  border-top: 1px solid #f0f0f0;
  z-index: 1000;
  padding-bottom: env(safe-area-inset-bottom);
}

.tab-bar__container {
  display: flex;
  align-items: center;
  justify-content: space-around;
  height: 100rpx;
  background: #fff;
}

.tab-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  height: 100rpx;
  color: #999;
  transition: all 0.2s ease;
  position: relative;
}

.tab-item--active {
  color: #4361ee;
}

.tab-item__icon {
  font-size: 40rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  margin-bottom: 4rpx;
}

.tab-item__badge {
  position: absolute;
  top: -8rpx;
  right: -8rpx;
  background: #ff4757;
  color: #fff;
  border-radius: 50%;
  width: 32rpx;
  height: 32rpx;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20rpx;
  font-weight: bold;
}

.tab-item__label {
  font-size: 22rpx;
  font-weight: 500;
}

@media (min-width: 768px) {
  .bottom-tab-bar {
    display: none;
  }
}
</style>
