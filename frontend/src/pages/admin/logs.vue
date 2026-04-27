<template>
  <view class="page">
    <tm-navbar title="系统日志" :left-icon="true" />

    <scroll-view scroll-y class="content">
      <!-- 操作类型筛选 -->
      <view class="filter-bar">
        <picker mode="selector" :range="actionTypes" :value="filterIdx" @change="onFilterChange">
          <view class="picker-trigger">
            <tm-text :font-size="28" :label="actionTypes[filterIdx]" />
            <tm-icon name="arrow-down-s-line" :font-size="28" color="grey" />
          </view>
        </picker>
      </view>

      <!-- 日志时间线 -->
      <view class="timeline" v-if="logs.length > 0">
        <view v-for="log in logs" :key="log.id" class="timeline-item">
          <view class="timeline-dot">
            <BaseIcon class="dot-emoji" :name="getActionIcon(log.action_type)" :size="18" aria-hidden />
          </view>
          <view class="timeline-content">
            <view class="log-main">
              <tm-text :font-size="28" :font-weight="600" :label="log.operator_name || '系统'" />
              <tm-text :font-size="26" :label="' ' + (log.description || log.action_type)" />
            </view>
            <view v-if="log.target" class="log-target">
              <tm-tag color="blue" size="xs">{{ log.target }}</tm-tag>
            </view>
            <tm-text :font-size="22" color="grey" :label="relativeTime(log.created_at)" class="log-time" />
          </view>
        </view>
      </view>

      <!-- 空状态 -->
      <tm-sheet v-else-if="!loading" :margin="[32, 80]" :padding="[48, 48]" :round="12">
        <view class="empty-state">
          <BaseIcon class="empty-emoji" name="clipboard" :size="40" aria-hidden />
          <tm-text :font-size="30" color="grey" label="暂无日志" class="empty-title" />
        </view>
      </tm-sheet>

      <!-- 加载更多 -->
      <view class="load-more" v-if="hasMore && logs.length > 0">
        <tm-button size="s" skin="outlined" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中...' : '加载更多' }}
        </tm-button>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { adminApi } from '@/api/modules/admin'
import BaseIcon from '@/components/_base/Icon.vue'

const actionIconMap: Record<string, string> = {
  '新增教师': 'teacher', '创建班级': 'school', '封禁账号': 'shield',
  '解封账号': 'check', '重置密码': 'refresh', '学生调班': 'users',
  '新增学生': 'users', '编辑': 'file',
}
function getActionIcon(type: string) { return actionIconMap[type] || 'file' }

function relativeTime(ts: string): string {
  if (!ts) return ''
  const diff = Date.now() - new Date(ts).getTime()
  if (diff < 60000) return '刚刚'
  if (diff < 3600000) return Math.floor(diff / 60000) + ' 分钟前'
  if (diff < 86400000) return Math.floor(diff / 3600000) + ' 小时前'
  if (diff < 604800000) return Math.floor(diff / 86400000) + ' 天前'
  return new Date(ts).toLocaleDateString()
}

const actionTypes = ['全部操作', '新增教师', '创建班级', '封禁账号', '解封账号', '重置密码', '学生调班', '新增学生']
const filterIdx = ref(0)

const loading = ref(false)
const loadingMore = ref(false)
const logs = ref<any[]>([])
const page = ref(1)
const hasMore = ref(true)
const perPage = 20

onMounted(() => { fetchLogs() })

watch(filterIdx, () => {
  page.value = 1
  logs.value = []
  hasMore.value = true
  fetchLogs()
})

function onFilterChange(e: any) {
  filterIdx.value = e.detail.value
}

async function fetchLogs() {
  loading.value = true
  try {
    const params: any = { page: page.value, per_page: perPage }
    if (filterIdx.value > 0) params.action_type = actionTypes[filterIdx.value]
    const res: any = await adminApi.getLogs(params)
    const items = res.logs || res.data || res || []
    if (page.value === 1) {
      logs.value = items
    } else {
      logs.value.push(...items)
    }
    hasMore.value = items.length >= perPage
  } catch {
    uni.showToast({ title: '加载日志失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function loadMore() {
  loadingMore.value = true
  page.value++
  await fetchLogs()
  loadingMore.value = false
}
</script>

<style scoped>
.content { flex: 1; }
.filter-bar { padding: 24rpx 32rpx; }
.picker-trigger {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16rpx 24rpx;
  border: 1px solid #e0e0e0;
  border-radius: 8rpx;
  background: #fafafa;
}
.timeline { padding: 0 32rpx; }
.timeline-item {
  display: flex; gap: 20rpx;
  padding: 20rpx 0;
  border-bottom: 1px solid #f0f0f0;
}
.timeline-item:last-child { border-bottom: none; }
.timeline-dot {
  width: 56rpx; height: 56rpx;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.dot-emoji { color: #4361ee; }
.timeline-content { flex: 1; min-width: 0; }
.log-main { display: flex; align-items: center; flex-wrap: wrap; }
.log-target { margin-top: 8rpx; }
.log-time { margin-top: 6rpx; }
.empty-state { display: flex; flex-direction: column; align-items: center; padding: 40rpx 0; }
.empty-emoji { color: #999; }
.empty-title { margin: 16rpx 0 8rpx; }
.load-more { display: flex; justify-content: center; padding: 24rpx 0; }
</style>
