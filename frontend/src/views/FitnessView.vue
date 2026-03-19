<template>
  <div class="fitness-page">
    <div class="page-header">
      <h2>健身记录</h2>
      <div class="header-actions">
        <el-button type="primary" :icon="Timer" @click="startExercise('situp')">
          仰卧起坐
        </el-button>
        <el-button type="success" :icon="Timer" @click="startExercise('pushup')">
          俯卧撑
        </el-button>
        <el-button type="warning" :icon="Timer" @click="startExercise('squat')">
          深蹲
        </el-button>
      </div>
    </div>

    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-row">
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#409eff"><DataAnalysis /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ stats.total_sessions }}</span>
              <span class="stat-label">总训练次数</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#67c23a"><TrendCharts /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ stats.total_reps }}</span>
              <span class="stat-label">总完成个数</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#e6a23c"><Trophy /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ stats.best_score }}</span>
              <span class="stat-label">最佳成绩</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#909399"><Histogram /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ stats.avg_score }}</span>
              <span class="stat-label">平均成绩</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 实时计数面板 -->
    <el-card v-if="isExerciseActive" class="live-panel" shadow="always">
      <div class="live-header">
        <div class="live-status">
          <span class="live-dot" :class="{ connected: wsConnected }"></span>
          <span>{{ wsConnected ? '已连接' : '未连接' }}</span>
        </div>
        <el-button type="danger" size="small" @click="stopExercise">停止</el-button>
      </div>
      <div class="live-counter">
        <div class="live-count">{{ liveCount }}</div>
        <div class="live-label">当前计数</div>
      </div>
      <div class="live-details">
        <el-tag>状态: {{ liveState }}</el-tag>
        <el-tag type="info">方向: {{ liveDirection }}</el-tag>
      </div>
    </el-card>

    <el-row :gutter="20" style="margin-top: 20px;">
      <!-- 运动记录表 -->
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>运动记录</span>
              <el-select
                v-model="filterType"
                placeholder="全部类型"
                clearable
                size="small"
                style="width: 140px;"
                @change="loadSessions"
              >
                <el-option label="仰卧起坐" value="situp" />
                <el-option label="俯卧撑" value="pushup" />
                <el-option label="深蹲" value="squat" />
              </el-select>
            </div>
          </template>
          <el-table
            :data="sessions"
            v-loading="loading"
            stripe
            style="width: 100%;"
          >
            <el-table-column label="日期" min-width="160">
              <template #default="{ row }">
                {{ formatTime(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="类型" width="120">
              <template #default="{ row }">
                <el-tag :type="exerciseTagType(row.exercise_type)" size="small">
                  {{ exerciseLabel(row.exercise_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="reps" label="个数" width="80" />
            <el-table-column label="时长" width="100">
              <template #default="{ row }">
                {{ formatDuration(row.duration) }}
              </template>
            </el-table-column>
            <el-table-column label="平均间隔" width="100">
              <template #default="{ row }">
                {{ row.avg_interval ? row.avg_interval.toFixed(1) + 's' : '--' }}
              </template>
            </el-table-column>
          </el-table>
          <div class="pagination-wrapper">
            <el-pagination
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total="totalSessions"
              layout="prev, pager, next"
              small
              @current-change="loadSessions"
            />
          </div>
        </el-card>
      </el-col>

      <!-- 排行榜 -->
      <el-col :span="8">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>排行榜</span>
              <el-select
                v-model="leaderboardType"
                size="small"
                style="width: 120px;"
                @change="loadLeaderboard"
              >
                <el-option label="仰卧起坐" value="situp" />
                <el-option label="俯卧撑" value="pushup" />
                <el-option label="深蹲" value="squat" />
              </el-select>
            </div>
          </template>
          <el-empty v-if="!leaderboard.length" description="暂无排行数据" :image-size="60" />
          <div v-else class="leaderboard-list">
            <div
              v-for="(item, idx) in leaderboard"
              :key="idx"
              class="leaderboard-item"
            >
              <span class="rank" :class="'rank-' + (idx + 1)">{{ idx + 1 }}</span>
              <span class="lb-name">{{ item.username || item.device_id }}</span>
              <span class="lb-score">{{ item.best_reps }} 个</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { api } from '@/api'
import { ElMessage } from 'element-plus'
import {
  Timer,
  DataAnalysis,
  TrendCharts,
  Trophy,
  Histogram,
} from '@element-plus/icons-vue'

const loading = ref(false)
const sessions = ref([])
const currentPage = ref(1)
const pageSize = 10
const totalSessions = ref(0)
const filterType = ref('')
const leaderboardType = ref('situp')
const leaderboard = ref([])

const isExerciseActive = ref(false)
const liveCount = ref(0)
const liveState = ref('init')
const liveDirection = ref('--')
const wsConnected = ref(false)
const ws = ref(null)
let reconnectTimer = null
let reconnectDelay = 3000

const stats = reactive({
  total_sessions: 0,
  total_reps: 0,
  best_score: 0,
  avg_score: 0,
})

const exerciseMap = {
  situp: '仰卧起坐',
  pushup: '俯卧撑',
  squat: '深蹲',
}

const exerciseTagMap = {
  situp: 'primary',
  pushup: 'success',
  squat: 'warning',
}

function exerciseLabel(type) {
  return exerciseMap[type] ?? type
}

function exerciseTagType(type) {
  return exerciseTagMap[type] ?? 'info'
}

function formatTime(ts) {
  if (!ts) return '--'
  return new Date(ts).toLocaleString('zh-CN')
}

function formatDuration(seconds) {
  if (seconds == null) return '--'
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  return m > 0 ? `${m}分${s}秒` : `${s}秒`
}

async function loadSessions() {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize,
    }
    if (filterType.value) params.exercise_type = filterType.value
    const res = await api.getExerciseSessions(params)
    sessions.value = res.data.items ?? res.data
    totalSessions.value = res.data.total ?? sessions.value.length
  } catch {
    ElMessage.warning('获取运动记录失败')
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  try {
    const res = await api.getExerciseStats('current')
    const data = res.data
    stats.total_sessions = data.total_sessions ?? 0
    stats.total_reps = data.total_reps ?? 0
    stats.best_score = data.best_score ?? 0
    stats.avg_score = data.avg_score != null ? Math.round(data.avg_score) : 0
  } catch {
    /* 统计加载失败时使用默认值 */
  }
}

async function loadLeaderboard() {
  try {
    const res = await api.getLeaderboard({ exercise_type: leaderboardType.value })
    leaderboard.value = res.data.items ?? res.data
  } catch {
    leaderboard.value = []
  }
}

async function startExercise(type) {
  if (ws.value && ws.value.readyState === WebSocket.OPEN) {
    ws.value.send(JSON.stringify({ command: 'start_exercise', exercise_type: type, duration: 60 }))
    ElMessage.success(`正在启动${exerciseLabel(type)}计数...`)
  } else {
    ElMessage.warning('未连接到设备，请检查网络')
  }
}

function stopExercise() {
  if (ws.value && ws.value.readyState === WebSocket.OPEN) {
    ws.value.send(JSON.stringify({ command: 'stop_exercise' }))
  }
  isExerciseActive.value = false
}

function connectWebSocket() {
  const url = `ws://${location.hostname}:9090/ws/fitness`
  const socket = new WebSocket(url)

  socket.onopen = () => {
    wsConnected.value = true
    reconnectDelay = 3000
  }

  socket.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data)
      if (msg.type !== 'fitness_update' || !msg.data) return

      const data = msg.data
      if (data.type === 'SitupCountUpdateEvent') {
        liveCount.value = data.count ?? 0
        liveState.value = data.state ?? 'init'
        liveDirection.value = data.direction ?? '--'
        isExerciseActive.value = true
      } else if (data.type === 'SitupSessionEndEvent') {
        isExerciseActive.value = false
        liveCount.value = 0
        liveState.value = 'init'
        loadSessions()
        loadStats()
      }
    } catch {
      /* 忽略非 JSON 消息 */
    }
  }

  socket.onclose = () => {
    wsConnected.value = false
    scheduleReconnect()
  }

  socket.onerror = () => {
    socket.close()
  }

  ws.value = socket
}

function scheduleReconnect() {
  if (reconnectTimer) return
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null
    connectWebSocket()
    reconnectDelay = Math.min(reconnectDelay * 2, 30000)
  }, reconnectDelay)
}

onMounted(() => {
  loadSessions()
  loadStats()
  loadLeaderboard()
  connectWebSocket()
})

onUnmounted(() => {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
  if (ws.value) {
    ws.value.onclose = null
    ws.value.close()
    ws.value = null
  }
})
</script>

<style scoped>
.fitness-page h2 {
  margin: 0;
  color: #303133;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-info {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

.leaderboard-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.leaderboard-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}

.leaderboard-item:last-child {
  border-bottom: none;
}

.rank {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 700;
  background-color: #e4e7ed;
  color: #606266;
}

.rank-1 {
  background-color: #f7ba2a;
  color: #fff;
}

.rank-2 {
  background-color: #c0c4cc;
  color: #fff;
}

.rank-3 {
  background-color: #cd7f32;
  color: #fff;
}

.lb-name {
  flex: 1;
  font-weight: 500;
}

.lb-score {
  font-size: 14px;
  color: #409eff;
  font-weight: 600;
}

.live-panel {
  margin: 20px 0;
  border: 2px solid #409eff;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { border-color: #409eff; }
  50% { border-color: #79bbff; }
}

.live-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.live-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #909399;
}

.live-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: #f56c6c;
}

.live-dot.connected {
  background-color: #67c23a;
}

.live-counter {
  text-align: center;
  padding: 20px 0;
}

.live-count {
  font-size: 72px;
  font-weight: 800;
  color: #409eff;
  line-height: 1;
}

.live-label {
  font-size: 16px;
  color: #909399;
  margin-top: 8px;
}

.live-details {
  display: flex;
  justify-content: center;
  gap: 12px;
}
</style>
