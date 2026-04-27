<template>
  <view class="desktop-sidebar">
    <view class="sidebar-brand">
      <text class="brand-name">AC_FS32</text>
    </view>
    <view class="sidebar-nav">
      <view
        v-for="item in navItems"
        :key="item.path"
        class="nav-item"
        :class="{ active: currentPath.includes(item.path) }"
        @click="navigate(item)"
      >
        <BaseIcon class="nav-icon" :name="item.icon" :size="20" :stroke-width="2.2" aria-hidden />
        <text class="nav-label">{{ item.label }}</text>
      </view>
    </view>
    <view class="sidebar-footer">
      <text class="footer-text">v1.19.0</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'

const currentPath = ref('')

const navItems = [
  { path: '/pages/index/index', label: '首页', icon: 'home' },
  { path: '/pages/devices/devices', label: '设备', icon: 'device' },
  { path: '/pages/map/map', label: '地图', icon: 'map' },
  { path: '/pages/conversation/conversation', label: '对话', icon: 'message' },
  { path: '/pages/fitness/fitness', label: '任务', icon: 'check' },
  { path: '/pages/settings/settings', label: '我的', icon: 'settings' },
]

onMounted(() => {
  updateCurrentPath()
})

function updateCurrentPath() {
  const pages = getCurrentPages()
  if (pages.length > 0) {
    currentPath.value = '/' + (pages[pages.length - 1] as any).route
  }
}

function navigate(item: typeof navItems[0]) {
  if (currentPath.value.includes(item.path)) return
  currentPath.value = item.path
  uni.switchTab({ url: item.path })
}
</script>

<style scoped>
.desktop-sidebar {
  width: 200px;
  height: 100vh;
  background: linear-gradient(180deg, #4361ee 0%, #3a51d4 100%);
  display: flex;
  flex-direction: column;
  position: fixed;
  left: 0;
  top: 0;
  z-index: 1000;
}

.sidebar-brand {
  padding: 24px 20px;
  border-bottom: 1px solid rgba(255,255,255,0.15);
}

.brand-name {
  font-size: 20px;
  font-weight: bold;
  color: #ffffff;
  letter-spacing: 1px;
}

.sidebar-nav {
  flex: 1;
  padding: 12px 0;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 20px;
  margin: 4px 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.2s;
}

.nav-item:hover {
  background: rgba(255,255,255,0.1);
}

.nav-item.active {
  background: rgba(255,255,255,0.2);
}

.nav-icon {
  color: rgba(255,255,255,0.9);
}

.nav-label {
  font-size: 15px;
  color: rgba(255,255,255,0.9);
  font-weight: 500;
}

.nav-item.active .nav-label {
  color: #ffffff;
  font-weight: 600;
}

.sidebar-footer {
  padding: 16px 20px;
  border-top: 1px solid rgba(255,255,255,0.15);
}

.footer-text {
  font-size: 12px;
  color: rgba(255,255,255,0.5);
}
</style>
