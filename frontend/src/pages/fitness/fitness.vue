<template>
  <view class="page">
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <text class="page-title">健身追踪</text>
      </view>
    </view>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 运动选择 -->
      <view class="section">
        <view class="exercise-types">
          <view
            class="exercise-btn"
            v-for="ex in exerciseTypes"
            :key="ex.type"
            :class="{ active: currentExercise === ex.type }"
            @click="selectExercise(ex.type)"
          >
            <text class="ex-icon">{{ ex.icon }}</text>
            <text class="ex-name">{{ ex.name }}</text>
          </view>
        </view>
      </view>

      <!-- 实时计数 -->
      <view class="section">
        <view class="counter-card">
          <text class="counter-label">{{ exerciseName }}</text>
          <text class="counter-value">{{ count }}</text>
          <text class="counter-unit">次</text>
          <view class="counter-controls">
            <button class="ctrl-btn start" @click="startExercise" v-if="!exercising">
              ▶ 开始
            </button>
            <button class="ctrl-btn stop" @click="stopExercise" v-else>
              ⏹ 停止
            </button>
          </view>
          <view class="ws-status">
            <view class="ws-dot" :class="wsConnected ? 'online' : 'offline'" />
            <text class="ws-text">{{ wsConnected ? '实时连接' : '未连接' }}</text>
          </view>
        </view>
      </view>

      <!-- 统计 -->
      <view class="section" v-if="stats">
        <text class="section-title">统计</text>
        <view class="stats-grid">
          <view class="stats-card">
            <text class="stats-value">{{ stats.total_sessions }}</text>
            <text class="stats-label">总训练</text>
          </view>
          <view class="stats-card">
            <text class="stats-value">{{ stats.total_reps }}</text>
            <text class="stats-label">总次数</text>
          </view>
          <view class="stats-card">
            <text class="stats-value">{{ stats.best_score }}</text>
            <text class="stats-label">最佳</text>
          </view>
          <view class="stats-card">
            <text class="stats-value">{{ Math.round(stats.avg_score) }}</text>
            <text class="stats-label">平均</text>
          </view>
        </view>
      </view>

      <!-- 历史记录 -->
      <view class="section">
        <text class="section-title">历史记录</text>
        <view class="history-list" v-if="sessions.length > 0">
          <view class="history-item" v-for="s in sessions" :key="s.id">
            <view class="history-info">
              <text class="history-type">{{ getExerciseName(s.exercise_type) }}</text>
              <text class="history-date">{{ formatDate(s.created_at) }}</text>
            </view>
            <view class="history-result">
              <text class="history-count">{{ s.count }} 次</text>
              <text class="history-duration">{{ s.duration }}s</text>
            </view>
          </view>
        </view>
        <view class="empty-small" v-else>
          <text class="empty-text">暂无记录</text>
        </view>
        <button class="load-more" v-if="hasMore" @click="loadMore">加载更多</button>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { fitnessApi, type FitnessSession, type FitnessStats } from '@/api/modules/fitness'
import { createFitnessWs, type WebSocketManager } from '@/utils/websocket'

const statusBarHeight = getStatusBarHeight()
const currentExercise = ref('situp')
const count = ref(0)
const exercising = ref(false)
const wsConnected = ref(false)
const refreshing = ref(false)
const stats = ref<FitnessStats | null>(null)
const sessions = ref<FitnessSession[]>([])
const page = ref(1)
const hasMore = ref(true)
let fitnessWs: WebSocketManager | null = null

const exerciseTypes = [
  { type: 'situp', name: '仰卧起坐', icon: '🏋️' },
  { type: 'pushup', name: '俯卧撑', icon: '💪' },
  { type: 'squat', name: '深蹲', icon: '🦵' },
]

const exerciseName = computed(() => {
  const ex = exerciseTypes.find((e) => e.type === currentExercise.value)
  return ex?.name || ''
})

onMounted(async () => {
  fitnessWs = createFitnessWs({
    onConnect: () => { wsConnected.value = true },
    onClose: () => { wsConnected.value = false },
  })
  fitnessWs.on('fitness_update', (msg) => {
    if (msg.data) {
      if (msg.data.count !== undefined) count.value = msg.data.count
      if (msg.data.state === 'stopped') exercising.value = false
    }
  })
  await loadSessions()
  loadStats()
})

onUnmounted(() => {
  fitnessWs?.close()
})

function selectExercise(type: string) {
  if (exercising.value) return
  currentExercise.value = type
}

function startExercise() {
  count.value = 0
  exercising.value = true
  fitnessWs?.send({ command: 'start_exercise', exercise_type: currentExercise.value, duration: 60 })
}

function stopExercise() {
  exercising.value = false
  fitnessWs?.send({ command: 'stop_exercise' })
  setTimeout(() => { loadSessions(); loadStats() }, 1000)
}

async function onRefresh() {
  refreshing.value = true
  page.value = 1
  await Promise.all([loadSessions(), loadStats()])
  refreshing.value = false
}

async function loadSessions() {
  try {
    const res = await fitnessApi.getSessions({ page: page.value, limit: 10 })
    sessions.value = page.value === 1 ? res.sessions : [...sessions.value, ...res.sessions]
    hasMore.value = sessions.value.length < res.total
  } catch (_) {}
}

async function loadStats() {
  try {
    stats.value = await fitnessApi.getStats('all')
  } catch (_) {}
}

function loadMore() {
  page.value++
  loadSessions()
}

function getExerciseName(type: string) {
  const ex = exerciseTypes.find((e) => e.type === type)
  return ex?.name || type
}

function formatDate(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${d.getMinutes().toString().padStart(2, '0')}`
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.header { background: #fff; border-bottom: 1rpx solid #eee; }
.header-content { padding: 24rpx 32rpx; }
.page-title { font-size: 36rpx; font-weight: bold; color: #1a1d23; }
.content { height: calc(100vh - 160rpx); }
.section { padding: 24rpx 24rpx 0; }
.section-title { font-size: 30rpx; font-weight: bold; color: #333; margin-bottom: 16rpx; display: block; }
.exercise-types { display: flex; gap: 16rpx; }
.exercise-btn {
  flex: 1; background: #fff; border-radius: 16rpx; padding: 24rpx;
  text-align: center; border: 2rpx solid transparent;
  box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.exercise-btn.active { border-color: #4361ee; background: #eef0ff; }
.ex-icon { font-size: 40rpx; display: block; }
.ex-name { font-size: 24rpx; color: #666; margin-top: 8rpx; display: block; }
.counter-card {
  background: #fff; border-radius: 24rpx; padding: 48rpx;
  text-align: center; box-shadow: 0 4rpx 20rpx rgba(0,0,0,0.08);
}
.counter-label { font-size: 28rpx; color: #666; display: block; }
.counter-value { font-size: 120rpx; font-weight: bold; color: #4361ee; display: block; line-height: 1.2; }
.counter-unit { font-size: 28rpx; color: #999; display: block; }
.counter-controls { margin-top: 32rpx; }
.ctrl-btn {
  width: 60%; height: 88rpx; border: none; border-radius: 44rpx;
  font-size: 32rpx; font-weight: 500; line-height: 88rpx;
}
.ctrl-btn.start { background: #4361ee; color: #fff; }
.ctrl-btn.stop { background: #ef4444; color: #fff; }
.ws-status { display: flex; align-items: center; justify-content: center; gap: 8rpx; margin-top: 20rpx; }
.ws-dot { width: 12rpx; height: 12rpx; border-radius: 50%; }
.ws-dot.online { background: #10b981; }
.ws-dot.offline { background: #d1d5db; }
.ws-text { font-size: 22rpx; color: #999; }
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12rpx; }
.stats-card {
  background: #fff; border-radius: 12rpx; padding: 20rpx;
  text-align: center; box-shadow: 0 2rpx 8rpx rgba(0,0,0,0.04);
}
.stats-value { font-size: 32rpx; font-weight: bold; color: #333; display: block; }
.stats-label { font-size: 22rpx; color: #999; margin-top: 4rpx; display: block; }
.history-list { display: flex; flex-direction: column; gap: 12rpx; }
.history-item {
  background: #fff; border-radius: 12rpx; padding: 20rpx 24rpx;
  display: flex; justify-content: space-between; align-items: center;
}
.history-type { font-size: 28rpx; color: #333; display: block; }
.history-date { font-size: 22rpx; color: #999; margin-top: 4rpx; display: block; }
.history-count { font-size: 28rpx; font-weight: 600; color: #4361ee; display: block; text-align: right; }
.history-duration { font-size: 22rpx; color: #999; display: block; text-align: right; }
.load-more {
  margin-top: 16rpx; background: #fff; border: 1rpx solid #eee;
  border-radius: 12rpx; height: 72rpx; line-height: 72rpx;
  font-size: 26rpx; color: #666;
}
.empty-small { padding: 40rpx 0; text-align: center; }
.empty-text { font-size: 26rpx; color: #999; }
</style>
