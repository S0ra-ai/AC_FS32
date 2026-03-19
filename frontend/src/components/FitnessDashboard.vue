<template>
  <el-card class="fitness-dashboard">
    <template #header>
      <div class="card-header">
        <span>今日运动</span>
        <el-button text size="small" @click="$router.push('/fitness')">
          查看全部
        </el-button>
      </div>
    </template>

    <!-- 今日摘要 -->
    <div class="today-summary">
      <div class="summary-item">
        <span class="summary-value">{{ todayStats.count }}</span>
        <span class="summary-label">训练次数</span>
      </div>
      <div class="summary-item">
        <span class="summary-value">{{ formatDuration(todayStats.duration) }}</span>
        <span class="summary-label">总时长</span>
      </div>
      <div class="summary-item">
        <span class="summary-value">{{ todayStats.reps }}</span>
        <span class="summary-label">总个数</span>
      </div>
    </div>

    <!-- 实时状态 -->
    <div v-if="activeExercise" class="active-exercise">
      <el-tag type="success" effect="dark" size="small">进行中</el-tag>
      <span class="active-type">{{ exerciseLabel(activeExercise.exercise_type) }}</span>
      <span class="active-reps">{{ activeExercise.reps }} 个</span>
    </div>

    <!-- 最近一次 -->
    <div v-if="lastSession" class="last-session">
      <span class="last-label">上次训练:</span>
      <el-tag :type="exerciseTagType(lastSession.exercise_type)" size="small">
        {{ exerciseLabel(lastSession.exercise_type) }}
      </el-tag>
      <span class="last-detail">{{ lastSession.reps }} 个</span>
      <span class="last-time">{{ formatTime(lastSession.created_at) }}</span>
    </div>

    <!-- 快捷开始 -->
    <div class="quick-start">
      <el-button type="primary" size="small" @click="startExercise('situp')">
        仰卧起坐
      </el-button>
      <el-button type="success" size="small" @click="startExercise('pushup')">
        俯卧撑
      </el-button>
      <el-button type="warning" size="small" @click="startExercise('squat')">
        深蹲
      </el-button>
    </div>
  </el-card>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { api } from '@/api'
import { ElMessage } from 'element-plus'

const todayStats = reactive({
  count: 0,
  duration: 0,
  reps: 0,
})

const lastSession = ref(null)
const activeExercise = ref(null)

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

function formatDuration(seconds) {
  if (!seconds) return '0分'
  const m = Math.floor(seconds / 60)
  const s = Math.round(seconds % 60)
  return m > 0 ? `${m}分${s}秒` : `${s}秒`
}

function formatTime(ts) {
  if (!ts) return '--'
  const d = new Date(ts)
  return d.toLocaleString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

async function loadDashboard() {
  try {
    const res = await api.getExerciseSessions({ page: 1, page_size: 1 })
    const items = res.data.items ?? res.data
    if (items.length) {
      lastSession.value = items[0]
      if (items[0].status === 'active') {
        activeExercise.value = items[0]
      }
    }
  } catch {
    /* 静默处理 */
  }

  try {
    const res = await api.getExerciseStats('current')
    const data = res.data
    todayStats.count = data.today_sessions ?? 0
    todayStats.duration = data.today_duration ?? 0
    todayStats.reps = data.today_reps ?? 0
  } catch {
    /* 静默处理 */
  }
}

async function startExercise(type) {
  try {
    await api.createExerciseSession({ exercise_type: type })
    ElMessage.success(`已开始${exerciseLabel(type)}计数`)
    loadDashboard()
  } catch {
    ElMessage.error('启动运动失败')
  }
}

onMounted(() => {
  loadDashboard()
})
</script>

<style scoped>
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.today-summary {
  display: flex;
  justify-content: space-around;
  padding: 12px 0;
  border-bottom: 1px solid #f0f0f0;
}

.summary-item {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.summary-value {
  font-size: 22px;
  font-weight: 700;
  color: #303133;
}

.summary-label {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.active-exercise {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 0;
  border-bottom: 1px solid #f0f0f0;
  animation: pulse-bg 2s infinite;
}

@keyframes pulse-bg {
  0%, 100% { background-color: transparent; }
  50% { background-color: #f0f9eb; }
}

.active-type {
  font-weight: 500;
}

.active-reps {
  margin-left: auto;
  font-weight: 600;
  color: #67c23a;
}

.last-session {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 0;
  font-size: 13px;
  color: #606266;
}

.last-label {
  color: #909399;
}

.last-detail {
  font-weight: 500;
}

.last-time {
  margin-left: auto;
  font-size: 12px;
  color: #c0c4cc;
}

.quick-start {
  display: flex;
  gap: 8px;
  padding-top: 12px;
}
</style>
