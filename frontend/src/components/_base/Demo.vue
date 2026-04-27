<template>
  <scroll-view scroll-y class="ds-demo">
    <AppNavBar title="核心组件" subtitle="DS-04 本地预览" />
    <view class="ds-demo__content">
      <SegmentedControl v-model="segment" :options="segments" />
      <Card title="机器人状态" frosted interactive>
        <view class="ds-demo__row">
          <Avatar name="智巡" status="online" />
          <view class="ds-demo__copy">
            <text class="text-headline">智巡一号</text>
            <text class="text-footnote">在线 · 电量 86%</text>
          </view>
          <ProgressRing :value="86" :size="56" />
        </view>
      </Card>
      <ListSection title="设置" footer="组件仅用于开发者本地手动 import，不接入正式路由。">
        <ListRow title="安全巡检" subtitle="启用任务提醒" icon="shield">
          <template #trailing><Switch v-model="enabled" /></template>
        </ListRow>
        <ListRow title="更多操作" value="长按菜单" icon="settings" chevron />
      </ListSection>
      <EmptyState title="暂无任务" description="稍后可在任务中心创建巡检计划" icon="clipboard" />
    </view>
    <TabBar v-model="tab" :items="tabs" />
  </scroll-view>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import AppNavBar from './AppNavBar.vue'
import Avatar from './Avatar.vue'
import Card from './Card.vue'
import EmptyState from './EmptyState.vue'
import ListRow from './ListRow.vue'
import ListSection from './ListSection.vue'
import ProgressRing from './ProgressRing.vue'
import SegmentedControl, { type SegmentedOption } from './SegmentedControl.vue'
import Switch from './Switch.vue'
import TabBar, { type TabBarItem } from './TabBar.vue'

const segment = ref('overview')
const enabled = ref(true)
const tab = ref('home')
const segments: SegmentedOption[] = [
  { label: '总览', value: 'overview' },
  { label: '控制', value: 'control' },
  { label: '告警', value: 'alerts' },
]
const tabs: TabBarItem[] = [
  { key: 'home', label: '首页', icon: 'home' },
  { key: 'device', label: '设备', icon: 'device', badge: 2 },
  { key: 'settings', label: '设置', icon: 'settings' },
]
</script>

<style scoped>
.ds-demo { min-height: 100vh; background: var(--bg-secondary); }
.ds-demo__content { display: flex; flex-direction: column; gap: var(--spacing-16); padding: var(--spacing-16); }
.ds-demo__row { display: flex; align-items: center; gap: var(--spacing-12); }
.ds-demo__copy { flex: 1; display: flex; flex-direction: column; color: var(--text-primary); }
</style>
