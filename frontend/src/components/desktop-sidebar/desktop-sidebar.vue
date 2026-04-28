<template>
  <view class="desktop-sidebar">
    <view class="sidebar-brand">
      <text class="brand-name">智巡 ZhiXun</text>
      <text class="brand-subtitle">家用陪伴小车</text>
    </view>
    <view class="sidebar-nav">
      <view
        v-for="item in PRIMARY_TABS"
        :key="item.path"
        class="nav-item"
        :class="{ active: isActive(item.path) }"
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
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import BaseIcon from '@/components/_base/Icon.vue'
import { PRIMARY_TABS, type PrimaryTabItem } from '@/config/navigation'

const currentPath = ref('')

onShow(updateCurrentPath)

function updateCurrentPath(): void {
  const pages = getCurrentPages()
  const current = pages[pages.length - 1] as { route?: string; $page?: { route?: string } } | undefined
  const route = current?.route || current?.$page?.route || ''
  currentPath.value = route ? `/${route}` : ''
}

function isActive(path: string): boolean {
  return currentPath.value === path || currentPath.value.includes(path)
}

function navigate(item: PrimaryTabItem): void {
  if (isActive(item.path)) return
  currentPath.value = item.path
  uni.switchTab({ url: item.path })
}
</script>

<style scoped>
.desktop-sidebar {
  width: 200px;
  height: 100vh;
  background: var(--material-chrome, rgba(255, 255, 255, 0.86));
  border-right: 1px solid var(--separator, rgba(60, 60, 67, 0.2));
  backdrop-filter: var(--backdrop-filter, blur(20px));
  -webkit-backdrop-filter: var(--backdrop-filter, blur(20px));
  display: flex;
  flex-direction: column;
  position: fixed;
  left: 0;
  top: 0;
  z-index: 1000;
}

.sidebar-brand {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 24px 20px;
  border-bottom: 1px solid var(--separator, rgba(60, 60, 67, 0.2));
}

.brand-name {
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary, #1d1d1f);
  letter-spacing: 0.2px;
}

.brand-subtitle {
  font-size: 12px;
  color: var(--text-secondary, #6e6e73);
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
  border-radius: 12px;
  cursor: pointer;
  color: var(--text-secondary, #6e6e73);
  transition: background-color 0.2s, color 0.2s;
}

.nav-item:hover {
  background: var(--fill-primary, rgba(120, 120, 128, 0.12));
}

.nav-item.active {
  background: var(--fill-secondary, rgba(0, 122, 255, 0.14));
  color: var(--brand-primary, #007aff);
}

.nav-icon,
.nav-label {
  color: currentColor;
}

.nav-label {
  font-size: 15px;
  font-weight: 600;
}

.sidebar-footer {
  padding: 16px 20px;
  border-top: 1px solid var(--separator, rgba(60, 60, 67, 0.2));
}

.footer-text {
  font-size: 12px;
  color: var(--text-tertiary, #8e8e93);
}
</style>
