<template>
  <view class="bottom-tab-bar">
    <BaseTabBar :items="tabItems" :model-value="activeKey" @change="onTabChange" />
  </view>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import BaseTabBar, { type TabBarItem } from '@/components/_base/TabBar.vue'
import { PRIMARY_TABS, matchPrimaryTab, type PrimaryTabItem } from '@/config/navigation'

const activeKey = ref(PRIMARY_TABS[0].key)

const tabItems = computed<TabBarItem[]>(() => PRIMARY_TABS.map(item => ({
  key: item.key,
  label: item.label,
  icon: item.icon,
})))

onShow(updateActiveTab)

function updateActiveTab(): void {
  const pages = getCurrentPages()
  const current = pages[pages.length - 1] as { route?: string; $page?: { route?: string } } | undefined
  const route = current?.route || current?.$page?.route || ''
  activeKey.value = matchPrimaryTab(route).key
}

function onTabChange(item: TabBarItem): void {
  const target = PRIMARY_TABS.find(tab => tab.key === item.key) as PrimaryTabItem | undefined
  if (!target) return
  activeKey.value = target.key
  uni.switchTab({ url: target.path })
}
</script>

<style scoped>
.bottom-tab-bar {
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 1000;
}

@media (min-width: 768px) {
  .bottom-tab-bar {
    display: none;
  }
}
</style>
