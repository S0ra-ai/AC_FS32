<template>
  <view class="page">
    <DesktopSidebar />

    <scroll-view
      class="content"
      scroll-y
      refresher-enabled
      :refresher-triggered="refreshing"
      @refresherrefresh="onRefresh"
    >
      <view class="hero">
        <view>
          <text class="eyebrow">智巡 ZhiXun</text>
          <text class="hero-title">家里的智能小车</text>
          <text class="hero-subtitle">实时查看状态、随时下达指令</text>
        </view>
        <view class="connection-pill" :class="isOnline ? 'connection-pill--online' : 'connection-pill--offline'">
          <view class="connection-dot" />
          <text>{{ isOnline ? '运行中' : '休眠中' }}</text>
        </view>
      </view>

      <view class="dashboard-grid">
        <view class="robot-card">
          <view class="robot-card__top">
            <view class="robot-icon-wrap">
              <view class="radar-pulse" />
              <view class="radar-pulse radar-pulse--delay" />
              <BaseIcon name="device" :size="40" :stroke-width="1.8" aria-hidden />
            </view>
            <view class="robot-title">
              <text class="robot-name">{{ primaryDevice.name }}</text>
              <text class="robot-meta">{{ primaryDevice.id }} · {{ primaryDevice.mode }}</text>
            </view>
            <view class="robot-status" :class="isOnline ? 'robot-status--online' : 'robot-status--offline'">
              <view class="status-pulse" />
              {{ isOnline ? '巡检中' : '待机' }}
            </view>
          </view>

          <view class="motion-strip">
            <view class="motion-track">
              <view class="motion-trail" />
              <view class="motion-car">
                <BaseIcon name="navigation" :size="16" aria-hidden />
              </view>
            </view>
            <view class="motion-meta">
              <text class="motion-eta">已完成 64% · 还剩约 1 分 10 秒</text>
            </view>
          </view>

          <view class="battery-row">
            <view>
              <text class="battery-value">{{ primaryDevice.battery }}%</text>
              <text class="battery-label">电量充足</text>
            </view>
            <view class="battery-track">
              <view class="battery-fill" :style="{ width: primaryDevice.battery + '%' }" />
            </view>
          </view>

          <view class="robot-meta-grid">
            <view class="meta-tile">
              <text class="meta-value">{{ primaryDevice.speed }}</text>
              <text class="meta-label">当前速度</text>
            </view>
            <view class="meta-tile">
              <text class="meta-value">{{ primaryDevice.pose }}</text>
              <text class="meta-label">所在位置</text>
            </view>
            <view class="meta-tile">
              <text class="meta-value">{{ primaryDevice.obstacle }}</text>
              <text class="meta-label">前方路况</text>
            </view>
          </view>
        </view>

        <view class="scene-card">
          <view class="section-head">
            <text class="section-title">快捷场景</text>
            <text class="section-link" @click="goToConversation">全部指令</text>
          </view>
          <view class="scene-grid">
            <view
              v-for="scene in scenes"
              :key="scene.key"
              class="scene-item"
              :class="{ 'scene-item--danger': scene.danger }"
              @click="runScene(scene)"
            >
              <view class="scene-icon">
                <BaseIcon :name="scene.icon" :size="24" :stroke-width="2" aria-hidden />
              </view>
              <text class="scene-label">{{ scene.label }}</text>
              <text class="scene-desc">{{ scene.desc }}</text>
            </view>
          </view>
        </view>
      </view>

      <view class="section charts-section">
        <view class="section-head">
          <text class="section-title">数据看板</text>
          <text class="section-caption">最近 24 小时 · 实时同步</text>
        </view>
        <view class="charts-grid">
          <view class="chart-card chart-card--battery">
            <view class="chart-head">
              <view>
                <text class="chart-eyebrow">电量趋势</text>
                <text class="chart-value">{{ primaryDevice.battery }}<text class="chart-unit">%</text></text>
              </view>
              <view class="chart-trend chart-trend--up">▲ 4.2%</view>
            </view>
            <view class="chart-body">
              <svg class="chart-svg" viewBox="0 0 320 96" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="batteryGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#34c759" stop-opacity="0.45" />
                    <stop offset="100%" stop-color="#34c759" stop-opacity="0" />
                  </linearGradient>
                </defs>
                <path :d="batteryAreaPath" fill="url(#batteryGrad)" />
                <path :d="batteryLinePath" fill="none" stroke="#34c759" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
                <circle :cx="batteryLast.x" :cy="batteryLast.y" r="4" fill="#fff" stroke="#34c759" stroke-width="2.5" />
              </svg>
              <view class="chart-axis">
                <text>00:00</text><text>06:00</text><text>12:00</text><text>18:00</text><text>现在</text>
              </view>
            </view>
          </view>

          <view class="chart-card chart-card--speed">
            <view class="chart-head">
              <view>
                <text class="chart-eyebrow">速度曲线</text>
                <text class="chart-value">0.40<text class="chart-unit"> m/s</text></text>
              </view>
              <view class="chart-trend chart-trend--neutral">巡航中</view>
            </view>
            <view class="chart-body">
              <svg class="chart-svg" viewBox="0 0 320 96" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="speedGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#007aff" stop-opacity="0.4" />
                    <stop offset="100%" stop-color="#007aff" stop-opacity="0" />
                  </linearGradient>
                </defs>
                <path :d="speedAreaPath" fill="url(#speedGrad)" />
                <path :d="speedLinePath" fill="none" stroke="#007aff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
                <circle :cx="speedLast.x" :cy="speedLast.y" r="4" fill="#fff" stroke="#007aff" stroke-width="2.5" />
              </svg>
              <view class="chart-axis">
                <text>−30 分</text><text>−20 分</text><text>−10 分</text><text>现在</text>
              </view>
            </view>
          </view>

          <view class="chart-card chart-card--tasks">
            <view class="chart-head">
              <view>
                <text class="chart-eyebrow">本周任务</text>
                <text class="chart-value">{{ weekTotal }}<text class="chart-unit"> 次</text></text>
              </view>
              <view class="chart-trend chart-trend--up">▲ 18%</view>
            </view>
            <view class="chart-body">
              <view class="bar-chart">
                <view v-for="(d, i) in weekData" :key="i" class="bar-col">
                  <view class="bar-stack">
                    <view class="bar-fill" :class="{ 'bar-fill--today': i === weekData.length - 1 }" :style="{ height: (d.value / weekMax * 100) + '%' }" />
                  </view>
                  <text class="bar-label">{{ d.label }}</text>
                </view>
              </view>
            </view>
          </view>

          <view class="chart-card chart-card--donut">
            <view class="chart-head">
              <view>
                <text class="chart-eyebrow">本月完成度</text>
                <text class="chart-value">92<text class="chart-unit">%</text></text>
              </view>
              <view class="chart-trend chart-trend--up">▲ 6%</view>
            </view>
            <view class="chart-body chart-body--donut">
              <view class="donut-wrap">
                <svg class="donut-svg" viewBox="0 0 120 120">
                  <circle cx="60" cy="60" r="48" fill="none" stroke="rgba(0,122,255,0.10)" stroke-width="14" />
                  <circle cx="60" cy="60" r="48" fill="none" stroke="#007aff" stroke-width="14" stroke-linecap="round"
                    stroke-dasharray="301.6" stroke-dashoffset="24" transform="rotate(-90 60 60)" />
                </svg>
                <view class="donut-center">
                  <text class="donut-num">142</text>
                  <text class="donut-label">已完成</text>
                </view>
              </view>
              <view class="donut-legend">
                <view class="legend-row"><view class="legend-dot legend-dot--done" /><text>巡检完成</text><text class="legend-val">128</text></view>
                <view class="legend-row"><view class="legend-dot legend-dot--warn" /><text>中途取消</text><text class="legend-val">9</text></view>
                <view class="legend-row"><view class="legend-dot legend-dot--err" /><text>异常中断</text><text class="legend-val">5</text></view>
              </view>
            </view>
          </view>
        </view>
      </view>

      <view class="section">
        <view class="section-head">
          <text class="section-title">实时状态</text>
          <text class="section-caption">{{ lastUpdateText }}</text>
        </view>
        <view class="status-grid">
          <view v-for="item in statusItems" :key="item.label" class="status-card">
            <view class="status-icon">
              <BaseIcon :name="item.icon" :size="21" aria-hidden />
            </view>
            <text class="status-value">{{ item.value }}</text>
            <text class="status-label">{{ item.label }}</text>
          </view>
        </view>
      </view>

      <view class="section two-column">
        <view class="workflow-card">
          <view class="section-head">
            <text class="section-title">当前任务</text>
            <view class="progress-badge">{{ workflow.progress }}%</view>
          </view>
          <text class="workflow-title">{{ workflow.title }}</text>
          <view class="workflow-track">
            <view
              v-for="step in workflow.steps"
              :key="step.name"
              class="workflow-step"
              :class="`workflow-step--${step.status}`"
            >
              <view class="step-dot" />
              <view>
                <text class="step-name">{{ step.name }}</text>
                <text class="step-desc">{{ step.desc }}</text>
              </view>
            </view>
          </view>
        </view>

        <view class="activity-card">
          <view class="section-head">
            <text class="section-title">最近动态</text>
            <text class="section-caption">智巡的小日记</text>
          </view>
          <view v-for="record in records" :key="record.id" class="activity-row">
            <view class="activity-dot" :class="`activity-dot--${record.tone}`" />
            <view class="activity-main">
              <text class="activity-title">{{ record.title }}</text>
              <text class="activity-subtitle">{{ record.subtitle }}</text>
            </view>
            <text class="activity-time">{{ record.time }}</text>
          </view>
        </view>
      </view>

      <view class="safe-spacer" />
    </scroll-view>

    <BottomTabBar />
  </view>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import DesktopSidebar from '@/components/desktop-sidebar/desktop-sidebar.vue'
import BottomTabBar from '@/components/BottomTabBar.vue'
import BaseIcon from '@/components/_base/Icon.vue'
import { useDeviceStore } from '@/store/device'
import { useSystemStore } from '@/store/system'
import { warningToast, successToast } from '@/utils/toast'

interface Scene {
  key: string
  label: string
  desc: string
  icon: string
  danger?: boolean
}

const deviceStore = useDeviceStore()
const systemStore = useSystemStore()
const refreshing = ref(false)

const fallbackDevice = {
  id: 'AC-FS32-CAR-01',
  name: '智巡小车',
  status: 'online',
  battery: 86,
  mode: '客厅巡检中',
  speed: '0.40 m/s',
  pose: '客厅 · 茶几旁',
  obstacle: '畅通',
}

const primaryDevice = computed(() => {
  const device = deviceStore.devices[0]
  if (!device) return fallbackDevice
  return {
    id: device.device_id || device.id,
    name: device.name || '智巡小车',
    status: device.status || fallbackDevice.status,
    battery: Number(device.battery ?? fallbackDevice.battery),
    mode: device.status === 'online' ? '客厅巡检中' : '本地待命',
    speed: '0.40 m/s',
    pose: '客厅 · 茶几旁',
    obstacle: '畅通',
  }
})

const isOnline = computed(() => primaryDevice.value.status !== 'offline')
const lastUpdateText = computed(() => {
  if (!systemStore.lastUpdate) return '刚刚同步'
  return `${new Date(systemStore.lastUpdate).toLocaleTimeString('zh-CN', { hour12: false })} 同步`
})

const scenes: Scene[] = [
  { key: 'patrol', label: '开始巡检', desc: '按路线执行', icon: 'navigation' },
  { key: 'mapping', label: '快速建图', desc: '采集空间', icon: 'map' },
  { key: 'return', label: '回到起点', desc: '安全返航', icon: 'route' },
  { key: 'chat', label: '语音指令', desc: '自然语言', icon: 'message' },
  { key: 'follow', label: '人员跟随', desc: '视觉跟踪', icon: 'camera' },
  { key: 'stop', label: '紧急停止', desc: '立即制动', icon: 'siren', danger: true },
]

const statusItems = computed(() => [
  { label: '电量', value: `${primaryDevice.value.battery}%`, icon: 'battery' },
  { label: '连接', value: isOnline.value ? '在线' : '待连接', icon: 'wifi' },
  { label: '速度', value: primaryDevice.value.speed, icon: 'activity' },
  { label: '避障', value: primaryDevice.value.obstacle, icon: 'shield' },
  { label: '位姿', value: primaryDevice.value.pose, icon: 'map' },
  { label: '模式', value: primaryDevice.value.mode, icon: 'settings' },
])

const workflow = reactive({
  title: '客厅日常巡检',
  progress: 64,
  steps: [
    { name: '收到指令', desc: '“客厅巡检一圈”', status: 'done' },
    { name: '路线规划', desc: '玄关 → 客厅 → 餐厅', status: 'done' },
    { name: '正在执行', desc: '已通过茶几，前方畅通', status: 'active' },
  ],
})

const records = [
  { id: 'r1', title: '开始巡检客厅', subtitle: '已经过沙发与茶几', time: '刚刚', tone: 'success' },
  { id: 'r2', title: '检测到家人', subtitle: '智巡停车并打了招呼', time: '1 分钟前', tone: 'info' },
  { id: 'r3', title: '充电桩就绪', subtitle: '电量低于 20% 将自动回充', time: '5 分钟前', tone: 'warning' },
]

// === 数据看板 ===
const W = 320
const H = 96

function buildPaths(values: number[], min: number, max: number) {
  const n = values.length
  const span = Math.max(max - min, 0.001)
  const stepX = W / (n - 1)
  const pad = 6
  const innerH = H - pad * 2
  const points = values.map((v, i) => {
    const x = i * stepX
    const y = pad + innerH - ((v - min) / span) * innerH
    return { x, y }
  })
  const linePath = points.map((p, i) => (i === 0 ? `M${p.x.toFixed(1)},${p.y.toFixed(1)}` : `L${p.x.toFixed(1)},${p.y.toFixed(1)}`)).join(' ')
  const areaPath = `${linePath} L${W},${H} L0,${H} Z`
  return { linePath, areaPath, last: points[points.length - 1] }
}

const batterySeries = [78, 79, 81, 80, 82, 83, 84, 84, 85, 86, 86, 87, 86, 86, 85, 86, 86, 87, 87, 86, 86, 85, 85, 86]
const speedSeries = [0.32, 0.30, 0.28, 0.34, 0.36, 0.38, 0.36, 0.34, 0.30, 0.28, 0.32, 0.36, 0.40, 0.42, 0.44, 0.42, 0.40, 0.38, 0.36, 0.40, 0.42, 0.40, 0.38, 0.40]

const battery = computed(() => buildPaths(batterySeries, 70, 100))
const batteryLinePath = computed(() => battery.value.linePath)
const batteryAreaPath = computed(() => battery.value.areaPath)
const batteryLast = computed(() => battery.value.last)

const speed = computed(() => buildPaths(speedSeries, 0.2, 0.5))
const speedLinePath = computed(() => speed.value.linePath)
const speedAreaPath = computed(() => speed.value.areaPath)
const speedLast = computed(() => speed.value.last)

const weekData = [
  { label: '一', value: 14 },
  { label: '二', value: 18 },
  { label: '三', value: 22 },
  { label: '四', value: 16 },
  { label: '五', value: 24 },
  { label: '六', value: 28 },
  { label: '日', value: 20 },
]
const weekMax = Math.max(...weekData.map((d) => d.value))
const weekTotal = weekData.reduce((s, d) => s + d.value, 0)

async function loadDashboard(): Promise<void> {
  await Promise.allSettled([
    deviceStore.fetchDevices(),
    systemStore.fetchAll(),
  ])
}

async function onRefresh(): Promise<void> {
  refreshing.value = true
  await loadDashboard()
  refreshing.value = false
  successToast('状态已刷新', 1000)
}

function runScene(scene: Scene): void {
  if (scene.key === 'stop') {
    uni.showModal({
      title: '紧急停止',
      content: '确定要发送急停指令吗？当前无真实设备时仅记录本地操作。',
      confirmText: '急停',
      cancelText: '取消',
      success(res) {
        if (res.confirm) warningToast('急停指令已进入待下发队列')
      },
    })
    return
  }
  if (scene.key === 'chat') {
    goToConversation()
    return
  }
  successToast(`${scene.label} 已加入任务队列`, 1200)
}

function goToConversation(): void {
  uni.switchTab({ url: '/pages/conversation/conversation' })
}

onMounted(() => {
  loadDashboard()
})
</script>

<style scoped>
.page {
  min-height: 100vh;
  overflow-x: hidden;
  background: var(--bg-secondary, #f2f2f7);
}

.content {
  min-height: 100vh;
  width: 100%;
  box-sizing: border-box;
  padding: 24px 24px 112px;
  overflow-x: hidden;
}

.hero,
.section-head,
.robot-card__top,
.battery-row,
.activity-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.hero {
  max-width: 1180px;
  margin: 0 auto 18px;
}

.eyebrow,
.section-caption,
.robot-meta,
.battery-label,
.meta-label,
.status-label,
.scene-desc,
.step-desc,
.activity-subtitle,
.activity-time {
  color: var(--text-secondary, rgba(60, 60, 67, 0.6));
  font-size: 12px;
  line-height: 16px;
}

.eyebrow {
  display: block;
  margin-bottom: 6px;
  color: var(--brand-primary, #007aff);
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.hero-title {
  display: block;
  color: var(--text-primary, #1d1d1f);
  font-size: 34px;
  line-height: 41px;
  font-weight: 800;
  letter-spacing: -0.4px;
}

.hero-subtitle {
  display: block;
  margin-top: 6px;
  color: var(--text-secondary, #6e6e73);
  font-size: 15px;
}

.connection-pill,
.robot-status,
.progress-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 999px;
  color: #1d1d1f;
  background: rgba(120, 120, 128, 0.12);
  font-size: 13px;
  font-weight: 700;
}

.connection-pill--online,
.robot-status--online {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.connection-pill--offline,
.robot-status--offline {
  color: #8a5a00;
  background: rgba(255, 204, 0, 0.18);
}

.connection-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.dashboard-grid,
.two-column {
  display: grid;
  max-width: 1180px;
  margin: 0 auto;
  gap: 16px;
}

.dashboard-grid {
  grid-template-columns: minmax(0, 1.18fr) minmax(320px, 0.82fr);
}

.two-column {
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
}

.robot-card,
.scene-card,
.status-card,
.workflow-card,
.activity-card {
  box-sizing: border-box;
  border: 1px solid rgba(60, 60, 67, 0.08);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 20px 50px rgba(15, 23, 42, 0.08);
}

.robot-card,
.scene-card,
.workflow-card,
.activity-card {
  padding: 22px;
}

.robot-icon-wrap,
.scene-icon,
.status-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 20px;
  color: var(--brand-primary, #007aff);
  background: rgba(0, 122, 255, 0.12);
}

.robot-icon-wrap {
  position: relative;
  width: 68px;
  height: 68px;
  overflow: hidden;
}

.radar-pulse {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  border: 2px solid rgba(0, 122, 255, 0.45);
  animation: radar 2.4s ease-out infinite;
}

.radar-pulse--delay {
  animation-delay: 1.2s;
}

@keyframes radar {
  0% { transform: scale(0.4); opacity: 0.9; }
  100% { transform: scale(1.3); opacity: 0; }
}

.status-pulse {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 0 0 currentColor;
  animation: statusPulse 1.6s ease-out infinite;
  margin-right: 6px;
}

@keyframes statusPulse {
  0% { box-shadow: 0 0 0 0 rgba(52, 199, 89, 0.55); }
  80% { box-shadow: 0 0 0 8px rgba(52, 199, 89, 0); }
  100% { box-shadow: 0 0 0 0 rgba(52, 199, 89, 0); }
}

.motion-strip {
  margin-top: 22px;
  padding: 14px 16px;
  border-radius: 18px;
  background: linear-gradient(135deg, rgba(0, 122, 255, 0.08), rgba(100, 210, 255, 0.12));
}

.motion-track {
  position: relative;
  height: 28px;
  margin-bottom: 8px;
}

.motion-trail {
  position: absolute;
  top: 13px;
  left: 0;
  right: 0;
  height: 2px;
  background-image: linear-gradient(90deg, rgba(0, 122, 255, 0.7) 50%, transparent 50%);
  background-size: 12px 2px;
  background-repeat: repeat-x;
}

.motion-car {
  position: absolute;
  top: 0;
  left: 64%;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #007aff;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 6px 16px rgba(0, 122, 255, 0.35);
}

.motion-eta {
  font-size: 12px;
  color: #335;
  font-weight: 600;
}

.robot-title {
  flex: 1;
  min-width: 0;
}

.robot-name,
.section-title,
.workflow-title,
.activity-title,
.status-value,
.meta-value,
.battery-value {
  color: var(--text-primary, #1d1d1f);
  font-weight: 800;
}

.robot-name {
  display: block;
  font-size: 24px;
  line-height: 30px;
}

.battery-row {
  margin: 18px 0;
}

.battery-value {
  display: block;
  font-size: 34px;
  line-height: 38px;
}

.battery-track {
  flex: 1;
  height: 10px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(120, 120, 128, 0.16);
}

.battery-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #34c759, #64d2ff);
}

.robot-meta-grid,
.status-grid,
.scene-grid {
  display: grid;
  gap: 12px;
}

.robot-meta-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.meta-tile {
  padding: 14px;
  border-radius: 18px;
  background: var(--bg-secondary, #f2f2f7);
}

.meta-value {
  display: block;
  font-size: 15px;
  line-height: 20px;
}

.section {
  max-width: 1180px;
  margin: 16px auto 0;
}

.section-title {
  font-size: 20px;
  line-height: 26px;
}

.section-link {
  color: var(--brand-primary, #007aff);
  font-size: 13px;
  font-weight: 700;
}

.scene-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  margin-top: 18px;
}

.scene-item {
  padding: 16px 12px;
  border-radius: 22px;
  background: var(--bg-secondary, #f2f2f7);
  transition: transform 0.2s ease, background 0.2s ease;
}

.scene-item:active {
  transform: scale(0.97);
}

.scene-item--danger .scene-icon {
  color: #ff3b30;
  background: rgba(255, 59, 48, 0.12);
}

.scene-icon {
  width: 44px;
  height: 44px;
  margin-bottom: 12px;
}

.scene-label,
.step-name {
  display: block;
  color: var(--text-primary, #1d1d1f);
  font-size: 14px;
  line-height: 19px;
  font-weight: 800;
}

.status-grid {
  grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
  margin-top: 12px;
}

.status-card {
  padding: 16px;
}

.status-icon {
  width: 38px;
  height: 38px;
  margin-bottom: 12px;
}

.status-value {
  display: block;
  min-height: 40px;
  font-size: 15px;
  line-height: 20px;
}

.workflow-title {
  display: block;
  margin-top: 10px;
  font-size: 22px;
}

.workflow-track {
  margin-top: 16px;
}

.workflow-step {
  display: flex;
  gap: 12px;
  padding: 12px 0;
}

.step-dot {
  width: 12px;
  height: 12px;
  margin-top: 4px;
  border-radius: 50%;
  background: rgba(120, 120, 128, 0.28);
}

.workflow-step--done .step-dot,
.activity-dot--success {
  background: #34c759;
}

.workflow-step--active .step-dot,
.activity-dot--info {
  background: #007aff;
}

.activity-dot--warning {
  background: #ffcc00;
}

.activity-row {
  padding: 13px 0;
  border-bottom: 1px solid rgba(60, 60, 67, 0.1);
}

.activity-row:last-child {
  border-bottom: 0;
}

.activity-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.activity-main {
  flex: 1;
  min-width: 0;
}

.activity-title {
  display: block;
  font-size: 15px;
  line-height: 20px;
}

.safe-spacer {
  height: calc(88px + env(safe-area-inset-bottom));
}

@media (min-width: 768px) {
  .content {
    width: calc(100vw - 200px);
    padding-bottom: 36px;
  }
}

@media (min-width: 768px) and (max-width: 1180px) {
  .dashboard-grid,
  .two-column {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 900px) {
  .dashboard-grid,
  .two-column,
  .status-grid {
    grid-template-columns: 1fr;
  }

  .scene-grid,
  .robot-meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero {
    align-items: flex-start;
    flex-direction: column;
  }
}

/* === 数据看板 === */
.charts-section {
  max-width: 1180px;
  margin: 0 auto 32px;
}

.charts-grid {
  margin-top: 16px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.chart-card {
  background: #fff;
  border-radius: 22px;
  padding: 18px 20px 14px;
  box-shadow: 0 6px 24px rgba(15, 23, 42, 0.06), 0 1px 0 rgba(15, 23, 42, 0.03);
  display: flex;
  flex-direction: column;
  min-height: 188px;
}

.chart-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.chart-eyebrow {
  display: block;
  color: #8e8e93;
  font-size: 12px;
  letter-spacing: 0.04em;
  font-weight: 600;
}

.chart-value {
  display: block;
  margin-top: 4px;
  color: #1d1d1f;
  font-size: 26px;
  line-height: 30px;
  font-weight: 800;
  letter-spacing: -0.4px;
}

.chart-unit {
  font-size: 13px;
  font-weight: 600;
  color: #6e6e73;
  margin-left: 2px;
}

.chart-trend {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.chart-trend--up {
  color: #1f7f3a;
  background: rgba(52, 199, 89, 0.14);
}

.chart-trend--neutral {
  color: #1f3b7d;
  background: rgba(0, 122, 255, 0.12);
}

.chart-body {
  margin-top: 12px;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
}

.chart-svg {
  width: 100%;
  height: 96px;
  display: block;
}

.chart-axis {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  color: #8e8e93;
  font-size: 11px;
}

/* bar chart */
.bar-chart {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  height: 110px;
}

.bar-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  height: 100%;
}

.bar-stack {
  width: 100%;
  flex: 1;
  display: flex;
  align-items: flex-end;
  border-radius: 8px 8px 4px 4px;
  background: rgba(0, 122, 255, 0.06);
  overflow: hidden;
}

.bar-fill {
  width: 100%;
  border-radius: 8px 8px 4px 4px;
  background: linear-gradient(180deg, #5ac8fa 0%, #007aff 100%);
  transition: height 0.4s ease;
}

.bar-fill--today {
  background: linear-gradient(180deg, #ff9f0a 0%, #ff453a 100%);
  box-shadow: 0 0 0 2px rgba(255, 159, 10, 0.18);
}

.bar-label {
  color: #8e8e93;
  font-size: 11px;
  font-weight: 600;
}

/* donut */
.chart-body--donut {
  flex-direction: row;
  align-items: center;
  gap: 18px;
}

.donut-wrap {
  position: relative;
  width: 120px;
  height: 120px;
  flex-shrink: 0;
}

.donut-svg {
  width: 120px;
  height: 120px;
}

.donut-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.donut-num {
  color: #1d1d1f;
  font-size: 26px;
  font-weight: 800;
  line-height: 30px;
}

.donut-label {
  color: #6e6e73;
  font-size: 11px;
  margin-top: 2px;
}

.donut-legend {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.legend-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #1d1d1f;
}

.legend-dot {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  flex-shrink: 0;
}

.legend-dot--done { background: #007aff; }
.legend-dot--warn { background: #ff9f0a; }
.legend-dot--err { background: #ff453a; }

.legend-val {
  margin-left: auto;
  font-weight: 700;
  color: #1d1d1f;
}

@media (max-width: 900px) {
  .charts-grid { grid-template-columns: 1fr; }
}
</style>
