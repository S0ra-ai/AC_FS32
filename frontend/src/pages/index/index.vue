<template>
  <view class="page">
    <desktop-sidebar />
    <!-- 渐变头部 -->
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <view class="header-top">
          <view>
            <text class="page-title">AC_FS32</text>
            <text class="page-subtitle">智能机器人控制系统</text>
          </view>
          <tm-tag
            size="s"
            :bgColor="systemStore.connected ? 'success' : 'error'"
            icon="wifi-line"
          >{{ systemStore.connected ? '已连接' : '离线' }}</tm-tag>
        </view>
      </view>
    </view>

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 运动统计卡片 -->
      <view class="section">
        <view class="stat-grid">
          <view class="stat-card stat-card--coral" @click="goToFitness">
            <text class="stat-card__icon">🔥</text>
            <text class="stat-card__value">{{ totalDuration }}</text>
            <text class="stat-card__unit">分钟</text>
            <text class="stat-card__label">运动总时长</text>
          </view>
          <view class="stat-card stat-card--gold">
            <text class="stat-card__icon">🏅</text>
            <text class="stat-card__value">{{ achievementCount }}</text>
            <text class="stat-card__unit">枚</text>
            <text class="stat-card__label">获得勋章</text>
          </view>
          <view class="stat-card stat-card--teal">
            <text class="stat-card__icon">📈</text>
            <text class="stat-card__value">{{ completionRate }}</text>
            <text class="stat-card__unit">%</text>
            <text class="stat-card__label">任务完成率</text>
          </view>
          <view class="stat-card stat-card--purple" @click="goToFitness">
            <text class="stat-card__icon">💪</text>
            <text class="stat-card__value">{{ weekSessionCount }}</text>
            <text class="stat-card__unit">次</text>
            <text class="stat-card__label">本周运动</text>
          </view>
        </view>
      </view>

      <!-- 快捷操作 -->
      <view class="section">
        <tm-text label="快捷操作" :fontSize="30" fontWeight="bold" color="#333" />
        <view class="action-grid">
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToMap">
            <view class="action-inner">
              <text class="action-icon">🗺️</text>
              <tm-text label="建图" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" color="#fff5f5" @click="emergencyStop">
            <view class="action-inner">
              <text class="action-icon">🛑</text>
              <tm-text label="急停" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToConversation">
            <view class="action-inner">
              <text class="action-icon">💬</text>
              <tm-text label="对话" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
          <tm-sheet :round="4" :margin="[0]" :padding="[24, 12]" :shadow="2" @click="goToFitness">
            <view class="action-inner">
              <text class="action-icon">🏋️</text>
              <tm-text label="健身" :fontSize="24" color="#666" />
            </view>
          </tm-sheet>
        </view>
      </view>

      <!-- 趋势图 + 时间线 双栏布局 -->
      <view class="section dashboard-row">
        <!-- 7天运动趋势 -->
        <view class="dashboard-col dashboard-col--chart">
          <view class="panel">
            <view class="panel__header">
              <text class="panel__title">📈 活力趋势</text>
              <text class="panel__subtitle">近7天运动记录</text>
            </view>
            <view class="chart-container" v-if="chartHasData">
              <!-- SVG 折线图 -->
              <view class="chart-wrapper">
                <svg
                  :viewBox="`0 0 ${chartWidth} ${chartHeight}`"
                  class="trend-chart"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <defs>
                    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stop-color="#4ECDC4" stop-opacity="0.4" />
                      <stop offset="100%" stop-color="#4ECDC4" stop-opacity="0.02" />
                    </linearGradient>
                  </defs>
                  <!-- 水平网格线 -->
                  <line
                    v-for="(_, i) in 5"
                    :key="'grid-' + i"
                    :x1="chartPadding.left"
                    :y1="chartPadding.top + (i * chartInnerHeight) / 4"
                    :x2="chartWidth - chartPadding.right"
                    :y2="chartPadding.top + (i * chartInnerHeight) / 4"
                    stroke="#e8e8e8"
                    stroke-width="0.5"
                    stroke-dasharray="3,3"
                  />
                  <!-- 填充区域 -->
                  <polygon :points="areaPoints" fill="url(#areaGrad)" />
                  <!-- 折线 -->
                  <polyline
                    :points="linePoints"
                    fill="none"
                    stroke="#4ECDC4"
                    stroke-width="2.5"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                  <!-- 数据点 -->
                  <circle
                    v-for="(pt, i) in chartPoints"
                    :key="'dot-' + i"
                    :cx="pt.x"
                    :cy="pt.y"
                    r="4"
                    fill="#fff"
                    stroke="#4ECDC4"
                    stroke-width="2"
                  />
                  <!-- 数据点数值 -->
                  <text
                    v-for="(pt, i) in chartPoints"
                    :key="'val-' + i"
                    :x="pt.x"
                    :y="pt.y - 10"
                    text-anchor="middle"
                    fill="#4ECDC4"
                    font-size="10"
                    font-weight="bold"
                  >{{ trendData[i].count }}</text>
                  <!-- X 轴日期标签 -->
                  <text
                    v-for="(pt, i) in chartPoints"
                    :key="'label-' + i"
                    :x="pt.x"
                    :y="chartHeight - 4"
                    text-anchor="middle"
                    fill="#999"
                    font-size="10"
                  >{{ trendData[i].label }}</text>
                </svg>
              </view>
            </view>
            <view class="chart-empty" v-else>
              <text class="chart-empty__icon">📊</text>
              <text class="chart-empty__text">暂无运动数据</text>
              <text class="chart-empty__hint">开始运动后将在此展示趋势</text>
            </view>
          </view>
        </view>

        <!-- 近期动态时间线 -->
        <view class="dashboard-col dashboard-col--timeline">
          <view class="panel">
            <view class="panel__header">
              <text class="panel__title">📋 近期动态</text>
            </view>
            <view class="timeline">
              <view
                v-for="(item, i) in timelineItems"
                :key="i"
                class="timeline-item"
              >
                <view class="timeline-item__gutter">
                  <view
                    class="timeline-item__dot"
                    :style="{ backgroundColor: item.color }"
                  />
                  <view v-if="i < timelineItems.length - 1" class="timeline-item__line" />
                </view>
                <view class="timeline-item__content">
                  <view class="timeline-item__header">
                    <text class="timeline-item__icon">{{ item.icon }}</text>
                    <text class="timeline-item__title">{{ item.title }}</text>
                  </view>
                  <text class="timeline-item__desc">{{ item.description }}</text>
                  <text class="timeline-item__time">{{ item.time }}</text>
                </view>
              </view>
              <view v-if="timelineItems.length === 0" class="timeline-empty">
                <text class="chart-empty__text">暂无动态</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <!-- 我的勋章 -->
      <view class="section" v-if="achievements.length > 0">
        <tm-text label="我的勋章" :fontSize="30" fontWeight="bold" color="#333" />
        <view class="badge-grid">
          <view
            v-for="(badge, i) in displayedAchievements"
            :key="i"
            class="badge-card"
            :class="{ 'badge-card--locked': !badge.unlocked }"
          >
            <text class="badge-card__icon">{{ badge.unlocked ? (badge.icon || '🏅') : '🔒' }}</text>
            <text class="badge-card__title">{{ badge.title }}</text>
            <text class="badge-card__date" v-if="badge.unlocked && badge.earned_at">{{ formatBadgeDate(badge.earned_at) }}</text>
            <text class="badge-card__date" v-else-if="!badge.unlocked">{{ badge.condition || '未解锁' }}</text>
          </view>
        </view>
      </view>

      <!-- 性能信息 -->
      <view class="section" v-if="systemStore.connected">
        <tm-text label="系统性能" :fontSize="30" fontWeight="bold" color="#333" />
        <tm-sheet :round="4" :margin="[0]" :padding="[24, 24]" :shadow="2">
          <view class="perf-item">
            <tm-text label="内存使用" :fontSize="26" color="#666" />
            <view class="perf-bar">
              <tm-progress
                :modelValue="memPercent"
                :color="memPercent > 80 ? 'error' : 'primary'"
                bgColor="info"
                showLabel
                :size="8"
                :round="4"
              />
            </view>
          </view>
          <view class="perf-item">
            <tm-text label="运行时间" :fontSize="26" color="#666" />
            <tm-text :label="uptimeText" :fontSize="26" fontWeight="500" color="#333" />
          </view>
        </tm-sheet>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { useDeviceStore } from '@/store/device'
import { useSystemStore } from '@/store/system'
import { fitnessApi, type FitnessSession } from '@/api/modules/fitness'
import { achievementApi } from '@/api/modules/achievement'

const statusBarHeight = getStatusBarHeight()
const deviceStore = useDeviceStore()
const systemStore = useSystemStore()
const refreshing = ref(false)

// ── 性能数据 ──
const memPercent = computed(() => Math.round(systemStore.performance.memory_percent || 0))
const uptimeSeconds = computed(() => Math.round(systemStore.performance.uptime_seconds || 0))
const uptimeText = computed(() => {
  const s = uptimeSeconds.value
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h}h ${m}m` : `${m}m`
})

// ── 运动统计卡片数据 ──
const sessions = ref<FitnessSession[]>([])
const achievementCount = ref(0)

// ── 勋章展示 ──
interface AchievementItem {
  id: string
  title: string
  icon?: string
  unlocked: boolean
  earned_at?: string
  condition?: string
}

const achievements = ref<AchievementItem[]>([])

const displayedAchievements = computed(() => achievements.value.slice(0, 6))

const totalDuration = computed(() => {
  const mins = sessions.value.reduce((sum, s) => sum + (s.duration || 0), 0)
  return Math.round(mins / 60)
})

const weekSessionCount = computed(() => {
  const now = Date.now()
  const weekAgo = now - 7 * 24 * 60 * 60 * 1000
  return sessions.value.filter((s) => new Date(s.created_at).getTime() >= weekAgo).length
})

const completionRate = computed(() => {
  if (sessions.value.length === 0) return 85
  const scored = sessions.value.filter((s) => s.score !== undefined && s.score !== null)
  if (scored.length === 0) return 85
  const avgScore = scored.reduce((sum, s) => sum + (s.score || 0), 0) / scored.length
  return Math.min(100, Math.round(avgScore))
})

// ── 7 天趋势图 ──
interface TrendPoint {
  label: string
  count: number
  date: string
}

const trendData = computed<TrendPoint[]>(() => {
  const days: TrendPoint[] = []
  const now = new Date()
  for (let i = 6; i >= 0; i--) {
    const d = new Date(now)
    d.setDate(d.getDate() - i)
    const dateStr = d.toISOString().slice(0, 10)
    const count = sessions.value.filter(
      (s) => s.created_at.slice(0, 10) === dateStr
    ).length
    days.push({
      label: `${d.getMonth() + 1}/${d.getDate()}`,
      count,
      date: dateStr,
    })
  }
  return days
})

const chartHasData = computed(() => trendData.value.some((d) => d.count > 0))

const chartWidth = 320
const chartHeight = 180
const chartPadding = { top: 24, right: 20, bottom: 24, left: 20 }
const chartInnerWidth = chartWidth - chartPadding.left - chartPadding.right
const chartInnerHeight = chartHeight - chartPadding.top - chartPadding.bottom

const chartPoints = computed(() => {
  const data = trendData.value
  const maxVal = Math.max(...data.map((d) => d.count), 1)
  return data.map((d, i) => ({
    x: chartPadding.left + (i / (data.length - 1)) * chartInnerWidth,
    y: chartPadding.top + chartInnerHeight - (d.count / maxVal) * chartInnerHeight,
  }))
})

const linePoints = computed(() =>
  chartPoints.value.map((p) => `${p.x},${p.y}`).join(' ')
)

const areaPoints = computed(() => {
  const pts = chartPoints.value
  if (pts.length === 0) return ''
  const bottom = chartPadding.top + chartInnerHeight
  const start = `${pts[0].x},${bottom}`
  const end = `${pts[pts.length - 1].x},${bottom}`
  return `${start} ${linePoints.value} ${end}`
})

// ── 近期动态时间线 ──
interface TimelineItem {
  icon: string
  title: string
  description: string
  time: string
  color: string
}

const timelineItems = computed<TimelineItem[]>(() => {
  const items: TimelineItem[] = []

  // 从最近的运动记录生成动态
  const recentSessions = [...sessions.value]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 3)

  for (const s of recentSessions) {
    items.push({
      icon: '🟢',
      title: '完成训练',
      description: `${formatExerciseName(s.exercise_type)} ${s.count}次`,
      time: formatRelativeTime(s.created_at),
      color: '#10b981',
    })
  }

  // 补充默认动态（勋章与系统提醒）
  if (achievementCount.value > 0) {
    items.push({
      icon: '🏅',
      title: '达成荣誉',
      description: `已获得 ${achievementCount.value} 枚勋章`,
      time: '近期',
      color: '#f59e0b',
    })
  }

  items.push({
    icon: '🔵',
    title: '系统提醒',
    description: '新的运动挑战已发布',
    time: '最近',
    color: '#3b82f6',
  })

  // 当没有运动记录时添加默认占位
  if (recentSessions.length === 0) {
    items.unshift(
      {
        icon: '🟢',
        title: '完成任务',
        description: '仰卧起坐训练 20次',
        time: '2 小时前',
        color: '#10b981',
      },
      {
        icon: '🏅',
        title: '达成荣誉',
        description: '首次运动勋章',
        time: '昨天',
        color: '#f59e0b',
      },
    )
  }

  return items.slice(0, 5)
})

function formatExerciseName(type: string): string {
  const names: Record<string, string> = {
    situp: '仰卧起坐',
    pushup: '俯卧撑',
    squat: '深蹲',
    jumpjack: '开合跳',
  }
  return names[type] || type
}

function formatRelativeTime(dateStr: string): string {
  const now = Date.now()
  const then = new Date(dateStr).getTime()
  const diff = now - then
  const minutes = Math.floor(diff / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 7) return `${days} 天前`
  return `${Math.floor(days / 7)} 周前`
}

// ── 数据加载 ──
onMounted(async () => {
  await loadData()
})

async function loadData() {
  try {
    await Promise.all([
      deviceStore.fetchDevices(),
      systemStore.fetchAll(),
      loadFitnessData(),
      loadAchievements(),
    ])
  } catch (_) {}
}

async function loadFitnessData() {
  try {
    const res = await fitnessApi.getSessions({ limit: 100 })
    sessions.value = res.sessions || []
  } catch (_) {
    sessions.value = []
  }
}

async function loadAchievements() {
  try {
    const [myRes, availableRes] = await Promise.all([
      achievementApi.getMyAchievements(),
      achievementApi.getAvailable(),
    ])
    const earned = Array.isArray(myRes) ? myRes : []
    achievementCount.value = earned.length
    const earnedIds = new Set(earned.map((a: any) => a.achievement_id || a.id))

    const all: AchievementItem[] = []
    const available = Array.isArray(availableRes) ? availableRes : []
    for (const a of available) {
      const id = a.id || a.achievement_id
      const earnedItem = earned.find((e: any) => (e.achievement_id || e.id) === id)
      all.push({
        id,
        title: a.title || a.name || '勋章',
        icon: a.icon || '🏅',
        unlocked: earnedIds.has(id),
        earned_at: earnedItem?.earned_at || earnedItem?.created_at,
        condition: a.condition || a.description || '未解锁',
      })
    }
    // Sort: unlocked first
    all.sort((a, b) => (a.unlocked === b.unlocked ? 0 : a.unlocked ? -1 : 1))
    achievements.value = all
  } catch (_) {
    achievementCount.value = 0
    achievements.value = []
  }
}

function formatBadgeDate(dateStr: string): string {
  const d = new Date(dateStr)
  return `${d.getMonth() + 1}/${d.getDate()}`
}

async function onRefresh() {
  refreshing.value = true
  await loadData()
  refreshing.value = false
}

// ── 导航 ──
function goToDevices() { uni.switchTab({ url: '/pages/devices/devices' }) }
function goToMap() { uni.navigateTo({ url: '/pages/map/map' }) }
function goToConversation() { uni.switchTab({ url: '/pages/conversation/conversation' }) }
function goToFitness() { uni.switchTab({ url: '/pages/fitness/fitness' }) }
function emergencyStop() {
  uni.showModal({
    title: '确认急停',
    content: '将立即停止所有电机运动',
    success: async (res) => {
      if (res.confirm) {
        try {
          const { systemApi } = await import('@/api/modules/system')
          await systemApi.shutdown({ graceful: true })
          uni.showToast({ title: '急停指令已发送', icon: 'success' })
        } catch (_) {
          uni.showToast({ title: '发送失败', icon: 'none' })
        }
      }
    },
  })
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  background: #f5f5f5;
}

.header {
  background: linear-gradient(135deg, #4361ee 0%, #6b83f2 100%);
  padding-bottom: 32rpx;
}

.header-content {
  padding: 24rpx 32rpx;
}

.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.page-title {
  font-size: 40rpx;
  font-weight: bold;
  color: #ffffff;
}

.page-subtitle {
  font-size: 24rpx;
  color: rgba(255, 255, 255, 0.8);
  margin-top: 4rpx;
  display: block;
}

.content {
  height: calc(100vh - 200rpx);
}

.section {
  padding: 24rpx 24rpx 0;
}

/* ── 统计卡片 ── */
.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16rpx;
  margin-top: 8rpx;
}

.stat-card {
  border-radius: 16rpx;
  padding: 28rpx 24rpx 24rpx;
  position: relative;
  overflow: hidden;
  box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
}

.stat-card::after {
  content: '';
  position: absolute;
  top: -30rpx;
  right: -20rpx;
  width: 100rpx;
  height: 100rpx;
  border-radius: 50%;
  opacity: 0.12;
  background: #fff;
}

.stat-card--coral {
  background: linear-gradient(135deg, #ff6b6b, #ee5a24);
  color: #fff;
}

.stat-card--gold {
  background: linear-gradient(135deg, #f9ca24, #f0932b);
  color: #fff;
}

.stat-card--teal {
  background: linear-gradient(135deg, #4ECDC4, #2ecc71);
  color: #fff;
}

.stat-card--purple {
  background: linear-gradient(135deg, #a55eea, #8854d0);
  color: #fff;
}

.stat-card__icon {
  font-size: 36rpx;
  display: block;
  margin-bottom: 8rpx;
}

.stat-card__value {
  font-size: 52rpx;
  font-weight: 800;
  line-height: 1.1;
  display: inline;
}

.stat-card__unit {
  font-size: 22rpx;
  opacity: 0.8;
  margin-left: 4rpx;
}

.stat-card__label {
  font-size: 22rpx;
  opacity: 0.85;
  display: block;
  margin-top: 6rpx;
}

/* ── 快捷操作 ── */
.action-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16rpx;
  margin-top: 16rpx;
}

.action-inner {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.action-icon {
  font-size: 44rpx;
  margin-bottom: 8rpx;
}

/* ── 仪表盘双栏 ── */
.dashboard-row {
  display: flex;
  flex-direction: column;
  gap: 24rpx;
}

.dashboard-col {
  min-width: 0;
}

.panel {
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.05);
}

.panel__header {
  margin-bottom: 20rpx;
}

.panel__title {
  font-size: 30rpx;
  font-weight: bold;
  color: #333;
  display: block;
}

.panel__subtitle {
  font-size: 22rpx;
  color: #999;
  margin-top: 4rpx;
  display: block;
}

/* ── SVG 趋势图 ── */
.chart-container {
  width: 100%;
  overflow: hidden;
}

.chart-wrapper {
  width: 100%;
  aspect-ratio: 320 / 180;
}

.trend-chart {
  width: 100%;
  height: 100%;
}

.chart-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48rpx 0;
}

.chart-empty__icon {
  font-size: 64rpx;
  margin-bottom: 16rpx;
}

.chart-empty__text {
  font-size: 28rpx;
  color: #999;
}

.chart-empty__hint {
  font-size: 22rpx;
  color: #bbb;
  margin-top: 8rpx;
}

/* ── 时间线 ── */
.timeline {
  padding: 0;
}

.timeline-item {
  display: flex;
  gap: 20rpx;
  min-height: 100rpx;
}

.timeline-item__gutter {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 24rpx;
  flex-shrink: 0;
}

.timeline-item__dot {
  width: 20rpx;
  height: 20rpx;
  border-radius: 50%;
  flex-shrink: 0;
  margin-top: 6rpx;
  box-shadow: 0 0 0 4rpx rgba(0, 0, 0, 0.05);
}

.timeline-item__line {
  width: 3rpx;
  flex: 1;
  background: #e8e8e8;
  margin: 6rpx 0;
}

.timeline-item__content {
  flex: 1;
  padding-bottom: 24rpx;
}

.timeline-item__header {
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.timeline-item__icon {
  font-size: 24rpx;
}

.timeline-item__title {
  font-size: 26rpx;
  font-weight: 600;
  color: #333;
}

.timeline-item__desc {
  font-size: 24rpx;
  color: #666;
  display: block;
  margin-top: 6rpx;
}

.timeline-item__time {
  font-size: 22rpx;
  color: #bbb;
  display: block;
  margin-top: 4rpx;
}

.timeline-empty {
  text-align: center;
  padding: 32rpx 0;
}

/* ── 性能面板 ── */
.perf-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16rpx;
}

.perf-item:last-child {
  margin-bottom: 0;
}

.perf-bar {
  flex: 1;
  margin: 0 16rpx;
}

/* ── 勋章 ── */
.badge-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16rpx;
  margin-top: 16rpx;
}

.badge-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20rpx 12rpx;
  border-radius: 12rpx;
  background: linear-gradient(135deg, #fff8e1, #fff3cd);
  box-shadow: 0 2rpx 8rpx rgba(0, 0, 0, 0.05);
}

.badge-card--locked {
  background: #f0f0f0;
}

.badge-card__icon {
  font-size: 40rpx;
  margin-bottom: 8rpx;
}

.badge-card__title {
  font-size: 22rpx;
  color: #333;
  font-weight: 600;
  text-align: center;
  line-height: 1.3;
}

.badge-card--locked .badge-card__title {
  color: #999;
}

.badge-card__date {
  font-size: 20rpx;
  color: #999;
  margin-top: 4rpx;
}

/* ── 桌面端响应式 ── */
@media screen and (min-width: 768px) {
  .stat-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
  }

  .dashboard-row {
    flex-direction: row;
  }

  .dashboard-col--chart {
    flex: 2;
  }

  .dashboard-col--timeline {
    flex: 1;
  }

  .quick-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}
</style>
