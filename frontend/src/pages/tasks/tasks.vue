<template>
  <view class="page tasks-page">
    <desktop-sidebar />
    <AppNavBar title="Tasks" subtitle="Mapping, build and autonomy jobs" />

    <scroll-view class="tasks-content" scroll-y refresher-enabled :refresher-triggered="refreshing" @refresherrefresh="refreshTasks">
      <view class="summary-grid">
        <Card title="Active" variant="elevated" padding="md">
          <view class="metric-row">
            <ProgressRing :value="tasksStore.overallProgress" :size="72" />
            <view class="metric-copy">
              <text class="metric-value">{{ tasksStore.runningTasks.length }}</text>
              <text class="metric-label">running or queued</text>
            </view>
          </view>
        </Card>
        <Card title="Maps" variant="elevated" padding="md">
          <view class="metric-row">
            <BaseIcon name="map" :size="44" :stroke-width="1.8" aria-hidden />
            <view class="metric-copy">
              <text class="metric-value">{{ tasksStore.maps.length }}</text>
              <text class="metric-label">available maps</text>
            </view>
          </view>
        </Card>
      </view>

      <ListSection title="Quick actions" footer="Autonomy is exposed only when the backend API is available.">
        <ListRow title="Refresh maps" subtitle="Load current mapping artifacts" icon="refresh" clickable @click="refreshTasks" />
        <ListRow title="Clear finished tasks" subtitle="Keep only active jobs in this device session" icon="check" clickable @click="tasksStore.clearFinished" />
      </ListSection>

      <ListSection title="Task queue">
        <template v-if="tasksStore.tasks.length">
          <ListRow
            v-for="task in tasksStore.tasks"
            :key="task.id"
            :title="task.title"
            :subtitle="formatTaskSubtitle(task)"
            :icon="taskIcon(task.kind)"
          >
            <template #title-extra>
              <Badge :content="task.status" :tone="badgeTone(task.status)" size="sm" />
            </template>
            <template #trailing>
              <text class="task-progress">{{ task.progress }}%</text>
            </template>
          </ListRow>
        </template>
        <EmptyState v-else icon="clipboard" title="No tasks yet" description="Start mapping or autonomy flows from device pages to populate this queue." />
      </ListSection>

      <ListSection title="Maps">
        <template v-if="tasksStore.maps.length">
          <ListRow
            v-for="map in tasksStore.maps"
            :key="map.id || map.name || map.created_at"
            :title="map.name || map.id || 'Unnamed map'"
            :subtitle="map.created_at || 'No timestamp'"
            icon="map"
          />
        </template>
        <EmptyState v-else icon="map" title="No maps loaded" description="Pull to refresh or run a mapping task from a device." />
      </ListSection>

      <view v-if="tasksStore.error" class="error-banner">
        <BaseIcon name="alert" :size="18" aria-hidden />
        <text>{{ tasksStore.error }}</text>
      </view>

      <view class="safe-spacer" />
    </scroll-view>

    <bottom-tab-bar />
  </view>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { AppNavBar, Badge, BaseIcon, Card, EmptyState, ListRow, ListSection, ProgressRing } from '@/components/_base'
import { useTasksStore, type TaskKind, type TaskStatus, type ZhiXunTask } from '@/store/tasks'

const tasksStore = useTasksStore()
const refreshing = ref(false)

onMounted(() => {
  refreshTasks()
})

async function refreshTasks(): Promise<void> {
  refreshing.value = true
  try {
    await tasksStore.fetchMaps()
  } catch (error) {
    console.warn('[Tasks] refresh failed', error)
  } finally {
    refreshing.value = false
  }
}

function taskIcon(kind: TaskKind): string {
  return ({ mapping: 'map', build: 'route', autonomy: 'navigation' } satisfies Record<TaskKind, string>)[kind]
}

function badgeTone(status: TaskStatus): 'default' | 'primary' | 'success' | 'warning' | 'danger' {
  if (status === 'succeeded') return 'success'
  if (status === 'failed' || status === 'aborted') return 'danger'
  if (status === 'running' || status === 'queued') return 'primary'
  return 'default'
}

function formatTaskSubtitle(task: ZhiXunTask): string {
  const device = task.deviceId ? `Device ${task.deviceId}` : 'No device selected'
  return `${device} · ${new Date(task.updatedAt).toLocaleString()}`
}
</script>

<style scoped>
.tasks-page {
  min-height: 100vh;
  background: var(--bg-secondary, #f2f2f7);
}

.tasks-content {
  height: calc(100vh - 118px);
  box-sizing: border-box;
  padding: var(--spacing-16);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--spacing-12);
}

.metric-row {
  display: flex;
  align-items: center;
  gap: var(--spacing-12);
  color: var(--brand-primary, #007aff);
}

.metric-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.metric-value {
  color: var(--text-primary, #1d1d1f);
  font-size: var(--font-size-title-1, 28px);
  line-height: var(--line-height-title-1, 34px);
  font-weight: var(--font-weight-bold, 700);
}

.metric-label,
.task-progress {
  color: var(--text-secondary, #6e6e73);
  font-size: var(--font-size-footnote, 13px);
}

.error-banner {
  display: flex;
  align-items: center;
  gap: var(--spacing-8);
  margin: var(--spacing-16) 0;
  padding: var(--spacing-12) var(--spacing-16);
  border: 1px solid rgba(255, 59, 48, 0.22);
  border-radius: var(--radius-xl);
  color: #ff3b30;
  background: rgba(255, 59, 48, 0.08);
}

.safe-spacer {
  height: calc(92px + env(safe-area-inset-bottom));
}

@media (min-width: 768px) {
  .tasks-content {
    max-width: 960px;
    height: 100vh;
    margin: 0 auto;
    padding-bottom: var(--spacing-24);
  }

  .safe-spacer {
    height: var(--spacing-24);
  }
}

@media (max-width: 480px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
