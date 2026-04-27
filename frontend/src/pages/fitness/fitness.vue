<template>
  <desktop-sidebar />
  <tm-navbar title="健身追踪" :showNavBack="false" />

  <tm-tabs :list="[{title:'训练'},{title:'排行榜'}]" v-model="activeTab" @change="onTabChange" />

  <scroll-view v-show="activeTab===0" scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
    <!-- 运动选择 -->
    <view class="section">
      <view class="exercise-types">
        <tm-button
          v-for="ex in exerciseTypes"
          :key="ex.type"
          :skin="currentExercise === ex.type ? '' : 'outlined'"
          size="n"
          @click="selectExercise(ex.type)"
        >{{ ex.icon }} {{ ex.name }}</tm-button>
      </view>
    </view>

    <!-- 实时计数 -->
    <view class="section">
      <tm-sheet round="24" :padding="[48,48,48,48]" :shadow="8">
        <view class="counter-inner">
          <tm-text :label="exerciseName" fontSize="28" color="#666" />
          <tm-text :label="String(count)" fontSize="120" color="#4361ee" :lineHeight="1.2" />
          <tm-text label="次" fontSize="28" color="#999" />
          <view class="counter-controls">
            <tm-button
              :bgColor="exercising ? 'red' : 'primary'"
              :round="12"
              size="n"
              block
              @click="exercising ? stopExercise() : startExercise()"
            >{{ exercising ? '停止' : '开始' }}</tm-button>
          </view>
          <view class="ws-row">
            <tm-tag
              size="xs"
              :bgColor="wsConnected ? 'green' : 'grey'"
              fontColor="white"
            >{{ wsConnected ? '实时连接' : '未连接' }}</tm-tag>
          </view>
        </view>
      </tm-sheet>
    </view>

    <!-- 统计 -->
    <view class="section" v-if="stats">
      <tm-text label="统计" fontSize="30" color="#333" />
      <view class="stats-grid">
        <tm-sheet round="12" :padding="[20,20,20,20]" :margin="[0,0,0,0]" :shadow="2" v-for="item in [
          { value: stats.total_sessions, label: '总训练' },
          { value: stats.total_reps, label: '总次数' },
          { value: stats.best_score, label: '最佳' },
          { value: Math.round(stats.avg_score), label: '平均' },
        ]" :key="item.label">
          <view class="stat-cell">
            <tm-text :label="String(item.value)" fontSize="32" color="#333" />
            <tm-text :label="item.label" fontSize="22" color="#999" />
          </view>
        </tm-sheet>
      </view>
    </view>

    <!-- 历史记录 -->
    <view class="section">
      <tm-text label="历史记录" fontSize="30" color="#333" />
      <view v-if="sessions.length > 0" class="history-list">
        <tm-cell
          v-for="s in sessions"
          :key="s.id"
          :title="getExerciseName(s.exercise_type)"
          :label="formatDate(s.created_at)"
          :link="false"
          :showBottomBorder="true"
          card
        >
          <template #right>
            <view class="history-right">
              <tm-text :label="`${s.count} 次`" fontSize="28" color="#4361ee" />
              <tm-text :label="`${s.duration}s`" fontSize="22" color="#999" />
            </view>
          </template>
        </tm-cell>
      </view>
      <view v-else class="empty-small">
        <tm-text label="暂无记录" color="#999" />
      </view>
      <view v-if="hasMore" class="section-bottom">
        <tm-button block skin="outlined" @click="loadMore">加载更多</tm-button>
      </view>
    </view>

    <view style="height: 40rpx;" />
  </scroll-view>

  <!-- 排行榜 -->
  <scroll-view v-show="activeTab===1" scroll-y class="content">
    <view class="section">
      <view class="exercise-types">
        <tm-button
          v-for="ex in exerciseTypes"
          :key="ex.type"
          :skin="currentExercise === ex.type ? '' : 'outlined'"
          size="n"
          @click="switchLeaderboardType(ex.type)"
        >{{ ex.icon }} {{ ex.name }}</tm-button>
      </view>
    </view>
    <view class="section">
      <view v-if="leaderboard.length > 0" class="leaderboard-list">
        <tm-cell
          v-for="(item, idx) in leaderboard"
          :key="idx"
          :title="'#' + (idx + 1) + ' ' + item.username"
          :desc="item.count + ' 次'"
          :link="false"
          :showBottomBorder="true"
          card
        >
          <template v-if="idx < 3" #avatar>
            <view class="medal">
              <tm-text :label="['🥇','🥈','🥉'][idx]" fontSize="36" />
            </view>
          </template>
          <template #right>
            <view class="leaderboard-score">
              <tm-text
                :label="String(item.count)"
                fontSize="32"
                :color="idx === 0 ? '#FFD700' : idx === 1 ? '#C0C0C0' : idx === 2 ? '#CD7F32' : '#666'"
              />
            </view>
          </template>
        </tm-cell>
      </view>
      <view v-else class="empty-small">
        <tm-text label="暂无排行数据" color="#999" />
      </view>
    </view>
    <view style="height: 40rpx;" />
  </scroll-view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
// BE-01: 模块已弃用（v1.35），路径迁至 _deprecated/，待 PG-01~12 重写时移除
import { fitnessApi, type FitnessSession, type FitnessStats, type ExerciseTypeItem } from '@/api/_deprecated/fitness'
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
const activeTab = ref(0)

interface LeaderboardEntry {
  username: string
  count: number
  score?: number
}
const leaderboard = ref<LeaderboardEntry[]>([])

let fitnessWs: WebSocketManager | null = null

const defaultExerciseTypes = [
  { type: 'situp', name: '仰卧起坐', icon: '🏋️' },
  { type: 'pushup', name: '俯卧撑', icon: '💪' },
  { type: 'squat', name: '深蹲', icon: '🦵' },
]
const exerciseTypes = ref(defaultExerciseTypes)

const exerciseName = computed(() => {
  const ex = exerciseTypes.value.find((e) => e.type === currentExercise.value)
  return ex?.name || ''
})

onMounted(async () => {
  fitnessWs = createFitnessWs({
    onConnect: () => { wsConnected.value = true },
    onClose: () => { wsConnected.value = false },
  })
  fitnessWs.on('fitness_update', (msg) => {
    const data = msg.data
    if (data && typeof data === 'object') {
      const payload = data as { count?: number; state?: string }
      if (payload.count !== undefined) count.value = payload.count
      if (payload.state === 'stopped') exercising.value = false
    }
  })
  await Promise.all([loadSessions(), loadStats(), loadExerciseTypes()])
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
    stats.value = await fitnessApi.getStats()
  } catch (_) {}
}

async function loadExerciseTypes() {
  try {
    const types = await fitnessApi.getExerciseTypes()
    if (Array.isArray(types) && types.length > 0) {
      exerciseTypes.value = types.map((t: ExerciseTypeItem) => ({
        type: t.name,
        name: t.name,
        icon: '🏃',
      }))
      if (!exerciseTypes.value.find(e => e.type === currentExercise.value)) {
        currentExercise.value = exerciseTypes.value[0].type
      }
    }
  } catch (_) {}
}

function loadMore() {
  page.value++
  loadSessions()
}

function getExerciseName(type: string) {
  const ex = exerciseTypes.value.find((e) => e.type === type)
  return ex?.name || type
}

function formatDate(ts: string) {
  if (!ts) return ''
  const d = new Date(ts)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${d.getMinutes().toString().padStart(2, '0')}`
}

async function onTabChange(index: number) {
  if (index === 1) {
    await loadLeaderboard()
  }
}

async function loadLeaderboard() {
  try {
    const res = await fitnessApi.getLeaderboard(currentExercise.value)
    leaderboard.value = Array.isArray(res) ? res : (res as any)?.items ?? []
  } catch (_) {
    leaderboard.value = []
  }
}

function switchLeaderboardType(type: string) {
  currentExercise.value = type
  loadLeaderboard()
}
</script>

<style scoped>
.content { height: calc(100vh - 100rpx); }
.section { padding: 24rpx 24rpx 0; }
.exercise-types { display: flex; gap: 16rpx; }
.exercise-types > * { flex: 1; }
.counter-inner { display: flex; flex-direction: column; align-items: center; }
.counter-controls { margin-top: 32rpx; width: 60%; }
.ws-row { margin-top: 20rpx; }
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12rpx; margin-top: 16rpx; }
.stat-cell { display: flex; flex-direction: column; align-items: center; }
.history-list { margin-top: 16rpx; }
.history-right { display: flex; flex-direction: column; align-items: flex-end; }
.empty-small { padding: 40rpx 0; text-align: center; }
.section-bottom { margin-top: 16rpx; }
.leaderboard-list { margin-top: 16rpx; }
.leaderboard-score { display: flex; align-items: center; }
.medal { display: flex; align-items: center; margin-right: 8rpx; }
</style>
