<template>
  <view class="page">
    <desktop-sidebar />

    <!-- 头部 -->
    <view class="header">
      <button class="back-btn" @click="goBack">← 返回</button>
      <text class="header-title">{{ task?.title || '任务详情' }}</text>
      <view style="width: 44px" />
    </view>

    <scroll-view class="content" scroll-y>
      <skeleton v-if="loading" variant="card" :lines="10" />

      <view v-else-if="task" class="task-container">
        <!-- 任务基本信息 -->
        <view class="section">
          <view class="task-header">
            <view class="task-title-row">
              <text class="task-title">{{ task.title }}</text>
              <view :class="['status-badge', `status-${task.status}`]">
                {{ getStatusText(task.status) }}
              </view>
            </view>
            <text class="task-desc">{{ task.description }}</text>
          </view>
        </view>

        <!-- 任务配置 -->
        <view class="section">
          <text class="section-title">配置信息</text>
          <view class="config-grid">
            <view class="config-item">
              <text class="config-label">创建时间</text>
              <text class="config-value">{{ formatDate(task.created_at) }}</text>
            </view>
            <view class="config-item">
              <text class="config-label">计划执行</text>
              <text class="config-value">{{ formatDate(task.scheduled_at) }}</text>
            </view>
            <view class="config-item">
              <text class="config-label">优先级</text>
              <view :class="['priority-badge', `priority-${task.priority}`]">
                {{ getPriorityText(task.priority) }}
              </view>
            </view>
            <view class="config-item">
              <text class="config-label">预计耗时</text>
              <text class="config-value">{{ task.estimated_duration }}分钟</text>
            </view>
          </view>
        </view>

        <!-- 任务参数 -->
        <view class="section" v-if="task.parameters && Object.keys(task.parameters).length > 0">
          <text class="section-title">任务参数</text>
          <view class="params-list">
            <view v-for="(value, key) in task.parameters" :key="key" class="param-item">
              <text class="param-name">{{ key }}</text>
              <text class="param-value">{{ value }}</text>
            </view>
          </view>
        </view>

        <!-- 执行日志 -->
        <view class="section">
          <view class="section-header">
            <text class="section-title">执行日志</text>
            <text v-if="logs.length > 0" class="log-count">{{ logs.length }}</text>
          </view>
          <view v-if="logs.length > 0" class="logs-list">
            <view v-for="log in logs" :key="log.id" class="log-item">
              <view class="log-header">
                <text :class="['log-level', `log-${log.level}`]">{{ log.level.toUpperCase() }}</text>
                <text class="log-time">{{ formatTime(log.timestamp) }}</text>
              </view>
              <text class="log-message">{{ log.message }}</text>
            </view>
          </view>
          <view v-else class="empty-logs">
            <text>暂无执行日志</text>
          </view>
        </view>

        <!-- 执行结果 -->
        <view class="section" v-if="task.status === 'completed' || task.status === 'failed'">
          <text class="section-title">执行结果</text>
          <view class="result-info">
            <view class="result-row">
              <text class="result-label">开始时间</text>
              <text class="result-value">{{ formatDate(task.started_at) }}</text>
            </view>
            <view class="result-row">
              <text class="result-label">结束时间</text>
              <text class="result-value">{{ formatDate(task.completed_at) }}</text>
            </view>
            <view class="result-row">
              <text class="result-label">耗时</text>
              <text class="result-value">{{ calculateDuration(task.started_at, task.completed_at) }}分钟</text>
            </view>
            <view v-if="task.result_data" class="result-row">
              <text class="result-label">结果数据</text>
              <text class="result-value">{{ JSON.stringify(task.result_data) }}</text>
            </view>
            <view v-if="task.error" class="result-row error">
              <text class="result-label">错误信息</text>
              <text class="result-value">{{ task.error }}</text>
            </view>
          </view>
        </view>

        <!-- 结果可视化 -->
        <view class="section" v-if="task.status === 'completed' && chartData">
          <text class="section-title">结果可视化</text>
          <trend-chart
            type="bar"
            :data="chartData"
            :loading="false"
          />
        </view>

        <!-- 行动按钮 -->
        <view class="actions">
          <button
            v-if="task.status === 'pending' || task.status === 'scheduled'"
            class="btn btn-primary"
            @click="editTask"
          >
            <BaseIcon name="edit-3" :size="16" aria-hidden />
            编辑
          </button>
          <button
            v-if="task.status === 'pending' || task.status === 'scheduled'"
            class="btn btn-success"
            @click="executeTask"
          >
            <BaseIcon name="play" :size="16" aria-hidden />
            执行
          </button>
          <button
            v-if="task.status === 'running' || task.status === 'scheduled'"
            class="btn btn-danger"
            @click="cancelTask"
          >
            <BaseIcon name="x" :size="16" aria-hidden />
            取消
          </button>
          <button
            v-if="task.status === 'completed' || task.status === 'failed'"
            class="btn btn-secondary"
            @click="deleteTask"
          >
            <BaseIcon name="trash-2" :size="16" aria-hidden />
            删除
          </button>
        </view>
      </view>

      <view v-else class="empty-state">
        <BaseIcon class="empty-icon" name="clipboard-list" :size="32" :stroke-width="1.8" aria-hidden />
        <text class="empty-text">任务未找到</text>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getStatusBarHeight } from '@/utils/platform'
import { tasksApi } from '@/api'
import { successToast, errorToastFromError } from '@/utils/toast'
import BaseIcon from '@/components/_base/Icon.vue'
import Toast from '@/components/Toast.vue'
import Skeleton from '@/components/Skeleton.vue'
import TrendChart from '@/components/TrendChart.vue'

const route = useRoute()
const taskId = ref(route.params.id as string || '')
const statusBarHeight = getStatusBarHeight()

const loading = ref(true)
const task = ref<any>(null)
const logs = ref<any[]>([])
const toastRef = ref<any>(null)

const chartData = computed(() => {
  if (!task.value?.result_data) return null
  const data = task.value.result_data
  if (Array.isArray(data)) {
    return data.map((item: any, idx: number) => ({
      label: `${idx}`,
      value: typeof item === 'number' ? item : 0,
    }))
  }
  return null
})

function getStatusText(status: string): string {
  const statusMap: Record<string, string> = {
    pending: '待执行',
    scheduled: '已计划',
    running: '运行中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消',
  }
  return statusMap[status] || status
}

function getPriorityText(priority: string): string {
  const priorityMap: Record<string, string> = {
    low: '低',
    normal: '中',
    high: '高',
    urgent: '紧急',
  }
  return priorityMap[priority] || priority
}

function formatDate(dateStr: string): string {
  if (!dateStr) return '--'
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatTime(timestamp: string): string {
  if (!timestamp) return '--'
  const date = new Date(timestamp)
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function calculateDuration(startStr: string, endStr: string): number {
  if (!startStr || !endStr) return 0
  const start = new Date(startStr).getTime()
  const end = new Date(endStr).getTime()
  return Math.round((end - start) / 60000)
}

async function loadTask(): Promise<void> {
  loading.value = true
  try {
    if (!taskId.value) {
      throw new Error('Task ID not found')
    }
    const res = await tasksApi.getTaskDetail(taskId.value)
    task.value = res
    await loadLogs()
  } catch (e) {
    errorToastFromError(e, '加载任务失败')
  } finally {
    loading.value = false
  }
}

async function loadLogs(): Promise<void> {
  try {
    const res = await tasksApi.getTaskLogs(taskId.value)
    logs.value = Array.isArray(res) ? res : (res?.data ?? [])
  } catch (e) {
    console.error('Load logs failed:', e)
  }
}

async function executeTask(): Promise<void> {
  try {
    await tasksApi.executeTask(taskId.value)
    successToast('任务已执行')
    await loadTask()
  } catch (e) {
    errorToastFromError(e, '执行失败')
  }
}

async function cancelTask(): Promise<void> {
  uni.showModal({
    title: '确认取消',
    content: '确定要取消此任务吗？',
    confirmText: '确定',
    cancelText: '取消',
    success: async (res) => {
      if (res.confirm) {
        try {
          await tasksApi.cancelTask(taskId.value)
          successToast('任务已取消')
          await loadTask()
        } catch (e) {
          errorToastFromError(e, '取消失败')
        }
      }
    },
  })
}

async function deleteTask(): Promise<void> {
  uni.showModal({
    title: '确认删除',
    content: '删除后无法恢复，确定要删除此任务吗？',
    confirmText: '删除',
    cancelText: '取消',
    success: async (res) => {
      if (res.confirm) {
        try {
          await tasksApi.deleteTask(taskId.value)
          successToast('任务已删除')
          uni.navigateBack()
        } catch (e) {
          errorToastFromError(e, '删除失败')
        }
      }
    },
  })
}

function editTask(): void {
  uni.navigateTo({
    url: `/pages/tasks/edit?id=${taskId.value}`,
  })
}

function goBack(): void {
  uni.navigateBack()
}

onMounted(() => {
  loadTask()
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #f5f5f5;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background: #fff;
  border-bottom: 1px solid #eee;
}

.back-btn {
  background: none;
  border: none;
  font-size: 16px;
  color: #007aff;
  padding: 8px;
  cursor: pointer;
}

.header-title {
  font-size: 18px;
  font-weight: bold;
  color: #333;
  flex: 1;
  text-align: center;
}

.content {
  flex: 1;
  overflow-y: auto;
}

.task-container {
  padding: 16px;
}

.section {
  margin-bottom: 16px;
  background: #fff;
  border-radius: 12px;
  padding: 20px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.section-title {
  display: block;
  font-size: 18px;
  font-weight: bold;
  color: #333;
  margin-bottom: 16px;
}

.log-count {
  font-size: 12px;
  color: #999;
  background: #f5f5f5;
  padding: 2px 8px;
  border-radius: 4px;
}

/* 任务头部 */
.task-header {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.task-title-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.task-title {
  font-size: 24px;
  font-weight: bold;
  color: #333;
  flex: 1;
}

.status-badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: bold;
  white-space: nowrap;
}

.status-pending {
  background: #fef08a;
  color: #854d0e;
}

.status-scheduled {
  background: #dbeafe;
  color: #0c4a6e;
}

.status-running {
  background: #ccfbf1;
  color: #134e4a;
}

.status-completed {
  background: #dcfce7;
  color: #166534;
}

.status-failed {
  background: #fee2e2;
  color: #991b1b;
}

.status-cancelled {
  background: #f3f4f6;
  color: #4b5563;
}

.task-desc {
  font-size: 14px;
  color: #666;
  line-height: 1.5;
}

/* 配置信息 */
.config-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.config-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.config-label {
  font-size: 12px;
  color: #999;
}

.config-value {
  font-size: 14px;
  font-weight: bold;
  color: #333;
}

.priority-badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: bold;
  max-width: 100px;
}

.priority-low {
  background: #dbeafe;
  color: #0c4a6e;
}

.priority-normal {
  background: #dcfce7;
  color: #166534;
}

.priority-high {
  background: #fcd34d;
  color: #78350f;
}

.priority-urgent {
  background: #fee2e2;
  color: #991b1b;
}

/* 参数列表 */
.params-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.param-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}

.param-item:last-child {
  border-bottom: none;
}

.param-name {
  font-size: 14px;
  color: #666;
  font-weight: bold;
}

.param-value {
  font-size: 14px;
  color: #333;
  text-align: right;
  max-width: 200px;
  word-break: break-word;
}

/* 日志列表 */
.logs-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 400px;
  overflow-y: auto;
}

.log-item {
  background: #f9fafb;
  border-left: 3px solid #e5e7eb;
  padding: 8px 12px;
  border-radius: 4px;
  font-size: 13px;
  font-family: monospace;
}

.log-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.log-level {
  display: inline-block;
  padding: 2px 6px;
  border-radius: 3px;
  font-size: 11px;
  font-weight: bold;
}

.log-info {
  background: #dbeafe;
  color: #0c4a6e;
}

.log-debug {
  background: #f3f4f6;
  color: #4b5563;
}

.log-warn {
  background: #fef08a;
  color: #854d0e;
}

.log-error {
  background: #fee2e2;
  color: #991b1b;
}

.log-time {
  font-size: 11px;
  color: #999;
}

.log-message {
  display: block;
  color: #333;
  line-height: 1.4;
}

.empty-logs {
  text-align: center;
  padding: 20px;
  color: #999;
  font-size: 14px;
}

/* 执行结果 */
.result-info {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-row {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}

.result-row:last-child {
  border-bottom: none;
}

.result-row.error {
  background: #fee2e2;
  padding: 8px;
  border-radius: 4px;
  border: 1px solid #fecaca;
}

.result-label {
  font-size: 14px;
  color: #666;
  font-weight: bold;
}

.result-value {
  font-size: 14px;
  color: #333;
  text-align: right;
  max-width: 60%;
  word-break: break-word;
}

/* 行动按钮 */
.actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 24px;
  padding: 0 16px 100px;
}

.btn {
  flex: 1;
  min-width: 120px;
  padding: 12px 16px;
  border: none;
  border-radius: 8px;
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  transition: all 0.2s;
}

.btn-primary {
  background: #4361ee;
  color: #fff;
}

.btn-primary:active {
  opacity: 0.8;
}

.btn-success {
  background: #10b981;
  color: #fff;
}

.btn-success:active {
  opacity: 0.8;
}

.btn-danger {
  background: #ef4444;
  color: #fff;
}

.btn-danger:active {
  opacity: 0.8;
}

.btn-secondary {
  background: #f5f5f5;
  color: #666;
}

.btn-secondary:active {
  opacity: 0.7;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  text-align: center;
}

.empty-icon {
  margin-bottom: 16px;
  color: #ccc;
}

.empty-text {
  font-size: 14px;
  color: #999;
}
</style>
