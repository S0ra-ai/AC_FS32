<template>
  <view class="showcase-page">
    <view class="topbar">
      <view class="brand">
        <view class="brand-mark">巡</view>
        <view>
          <text class="brand-name">智巡 ZhiXun</text>
          <text class="brand-subtitle">家庭安全巡检</text>
        </view>
      </view>
      <view class="topbar-status">
        <view class="status-pill" :class="{ 'status-pill--active': topStatusActive }">
          <view class="status-dot" />
          <text>{{ topStatusLabel }}</text>
        </view>
        <button class="ghost-button" type="button" @click="restartFlow">重新执行</button>
      </view>
    </view>

    <transition name="scene" mode="out-in">
      <view v-if="scene === 'command'" key="command" class="scene scene--command">
        <view class="command-card focus-in">
          <text class="eyebrow">指令中心</text>
          <text class="hero-title">一句话安排家庭巡检</text>
          <text class="hero-copy">选择预设指令后，智巡会生成可执行的车端任务，并实时回传结果。</text>

          <view class="prompt-card" @click="fillPreset">
            <view>
              <text class="prompt-label">预设指令</text>
              <text class="prompt-text">看看主卧中有没有人</text>
            </view>
            <view class="prompt-arrow">→</view>
          </view>

          <view class="composer">
            <input v-model="inputText" class="command-input" confirm-type="send" @confirm="startFlow" />
            <button class="primary-button" type="button" @click="startFlow">
              <text>发送</text>
            </button>
          </view>

          <view class="preview-grid">
            <view v-for="item in previewCards" :key="item.label" class="preview-card">
              <text class="preview-value">{{ item.value }}</text>
              <text class="preview-label">{{ item.label }}</text>
            </view>
          </view>
        </view>

        <view class="workflow-card slide-up">
          <view class="card-head">
            <view>
              <text class="section-label">用户可见工作流</text>
              <text class="section-title">从需求到动作</text>
            </view>
            <view class="progress-chip">{{ progress }}%</view>
          </view>
          <view class="workflow-list">
            <view
              v-for="step in visibleSteps"
              :key="step.key"
              class="workflow-step"
              :class="`workflow-step--${step.status}`"
            >
              <view class="step-marker">{{ step.status === 'done' ? '✓' : step.status === 'active' ? '•' : '' }}</view>
              <view>
                <text class="step-title">{{ step.title }}</text>
                <text class="step-desc">{{ step.desc }}</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="scene === 'response'" key="response" class="scene scene--response">
        <view class="video-shell video-shell--large zoom-in">
          <video
            id="response-video"
            class="video"
            src="/static/showcase/response.mp4"
            autoplay
            muted
            playsinline
            webkit-playsinline
            :controls="false"
          />
          <view class="video-gradient" />
          <view class="video-caption">
            <text class="caption-title">前往主卧</text>
            <text class="caption-subtitle">已接收指令，正在从客厅出发</text>
          </view>
          <view class="route-board">
            <view class="route-line">
              <view class="route-fill" :style="{ width: driveProgress + '%' }" />
            </view>
            <view class="route-points">
              <text>客厅</text>
              <text>走廊</text>
              <text>主卧</text>
            </view>
          </view>
        </view>

        <view class="side-panel">
          <text class="section-label">任务状态</text>
          <text class="section-title">{{ liveTitle }}</text>
          <text class="panel-copy">{{ liveCopy }}</text>
          <view class="metric-grid">
            <view class="metric-card">
              <text class="metric-value">自适应</text>
              <text class="metric-label">行驶状态</text>
            </view>
            <view class="metric-card">
              <text class="metric-value">92%</text>
              <text class="metric-label">定位质量</text>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="scene === 'dual'" key="dual" class="scene scene--dual">
        <view class="dual-main">
          <view class="video-shell dual-video dual-video--vehicle stagger-a">
            <view class="video-label">车端视角</view>
            <video
              id="vehicle-video"
              class="video"
              src="/static/showcase/vehicle-view-cropped.mp4"
              autoplay
              muted
              playsinline
              webkit-playsinline
              :controls="false"
            />
          </view>

          <view class="video-shell dual-video dual-video--third stagger-b">
            <view class="video-label">第三视角</view>
            <video
              id="third-video"
              class="video"
              src="/static/showcase/third-view-cropped.mp4"
              autoplay
              muted
              playsinline
              webkit-playsinline
              :controls="false"
            />
          </view>
        </view>

        <view class="mission-panel">
          <text class="section-label">车端回传</text>
          <text class="section-title">{{ liveTitle }}</text>
          <view class="signal-card" :class="{ 'signal-card--warning': showLimitNotice }">
            <text>{{ liveCopy }}</text>
          </view>
          <view class="telemetry-list">
            <view v-for="item in telemetry" :key="item.label" class="telemetry-row">
              <text>{{ item.label }}</text>
              <text>{{ item.value }}</text>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="scene === 'event'" key="event" class="scene scene--event">
        <view class="event-center expand-in">
          <view class="event-page-header">
            <text class="event-page-title">事件中心</text>
            <button class="event-read-btn" type="button">全部已读</button>
          </view>

          <view class="event-filter-bar">
            <view
              v-for="filter in eventFilters"
              :key="filter.label"
              class="event-filter"
              :class="{ 'event-filter--active': filter.active }"
            >
              <text>{{ filter.label }}</text>
              <text v-if="filter.count" class="event-filter-count">{{ filter.count }}</text>
            </view>
          </view>

          <view class="event-notification-list">
            <view class="event-notification event-notification--unread">
              <view class="notification-icon notification-icon--success">✓</view>
              <view class="notification-content">
                <view class="notification-header">
                  <text class="notification-title">主卧人员识别完成</text>
                  <text class="notification-time">刚刚</text>
                </view>
                <text class="notification-message">检测到马女士，主卧状态已更新。</text>
                <view class="notification-meta">
                  <text class="meta-tag">位置：主卧</text>
                  <text class="meta-tag">可信度：96%</text>
                  <text class="meta-tag">来源：智巡小车</text>
                </view>
              </view>
              <view class="notification-actions">
                <button class="event-action-btn" type="button">查看详情</button>
              </view>
            </view>

            <view
              v-for="event in eventItems"
              :key="event.title"
              class="event-notification"
            >
              <view class="notification-icon">{{ event.icon }}</view>
              <view class="notification-content">
                <view class="notification-header">
                  <text class="notification-title">{{ event.title }}</text>
                  <text class="notification-time">{{ event.time }}</text>
                </view>
                <text class="notification-message">{{ event.desc }}</text>
                <view class="notification-meta">
                  <text v-for="tag in event.tags" :key="tag" class="meta-tag">{{ tag }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>

        <view v-if="showToast" class="toast-card">
          <view class="toast-icon">✓</view>
          <view>
            <text class="toast-title">主卧状态已更新</text>
            <text class="toast-copy">已检测到马女士，事件已归档</text>
          </view>
        </view>
      </view>

      <view v-else key="algorithm" class="scene scene--algorithm">
        <view class="algorithm-board expand-in">
          <view class="algorithm-header">
            <view>
              <text class="eyebrow">算法回放</text>
              <text class="hero-title">从一句话到可执行动作</text>
              <text class="hero-copy">智巡把模糊需求转为目标、路径、约束和动作序列，并在执行中持续重规划。</text>
            </view>
            <view class="progress-chip">{{ algorithmProgress }}%</view>
          </view>

          <view class="algorithm-grid">
            <view class="command-chain">
              <view class="command-node command-node--input">
                <text class="node-label">输入</text>
                <text class="node-title">看看主卧中有没有人</text>
              </view>
              <view
                v-for="(node, index) in algorithmNodes"
                :key="node.title"
                class="command-node"
                :class="{ 'command-node--active': index <= activeAlgorithmIndex }"
              >
                <text class="node-label">{{ node.label }}</text>
                <text class="node-title">{{ node.title }}</text>
                <text class="node-desc">{{ node.desc }}</text>
              </view>
            </view>

            <view class="decompose-card">
              <text class="section-title">任务拆解动画</text>
              <view class="decompose-flow">
                <view
                  v-for="(stage, index) in decomposeStages"
                  :key="stage.title"
                  class="decompose-stage"
                  :class="{ 'decompose-stage--active': index <= activeAlgorithmIndex }"
                >
                  <view class="stage-index">{{ index + 1 }}</view>
                  <view>
                    <text class="stage-title">{{ stage.title }}</text>
                    <text class="stage-desc">{{ stage.desc }}</text>
                  </view>
                </view>
              </view>
              <view class="constraint-row">
                <view v-for="item in constraints" :key="item" class="constraint-chip">{{ item }}</view>
              </view>
            </view>

            <view class="action-card">
              <text class="section-title">动作序列</text>
              <view class="action-timeline">
                <view
                  v-for="(action, index) in actions"
                  :key="action"
                  class="action-item"
                  :class="{ 'action-item--active': index <= activeActionIndex }"
                >
                  <view class="action-dot" />
                  <text>{{ action }}</text>
                </view>
              </view>
            </view>
          </view>
        </view>
      </view>
    </transition>
  </view>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

type Scene = 'command' | 'response' | 'dual' | 'event' | 'algorithm'
type StepStatus = 'done' | 'active' | 'pending'

interface WorkflowStep {
  key: string
  title: string
  desc: string
  status: StepStatus
}

interface EventItem {
  title: string
  desc: string
  time: string
  icon: string
  tags: string[]
}

interface TelemetryItem {
  label: string
  value: string
}

const PRESET_COMMAND = '看看主卧中有没有人'

const scene = ref<Scene>('command')
const inputText = ref(PRESET_COMMAND)
const isRunning = ref(false)
const progress = ref(0)
const driveProgress = ref(0)
const liveTitle = ref('等待指令')
const liveCopy = ref('选择预设指令后即可开始执行。')
const showLimitNotice = ref(false)
const showToast = ref(false)
const activeAlgorithmIndex = ref(0)
const activeActionIndex = ref(0)
const timers: Array<ReturnType<typeof setTimeout>> = []
let commandAudio: HTMLAudioElement | null = null

const visibleSteps = ref<WorkflowStep[]>([
  { key: 'understand', title: '理解需求', desc: '确认目标是查看主卧是否有人', status: 'pending' },
  { key: 'route', title: '规划路线', desc: '从当前位置前往主卧', status: 'pending' },
  { key: 'safety', title: '安全检查', desc: '检查电量、定位和通行空间', status: 'pending' },
  { key: 'dispatch', title: '开始前往', desc: '下发车端动作并等待回传', status: 'pending' },
])

const telemetry = ref<TelemetryItem[]>([
  { label: '位置', value: '客厅 → 走廊' },
  { label: '行驶', value: '自适应' },
  { label: '定位', value: '稳定' },
  { label: '识别', value: '等待画面' },
])

const eventFilters = [
  { label: '全部', count: 8, active: true },
  { label: '未读', count: 1, active: false },
  { label: '设备', count: 3, active: false },
  { label: '巡检', count: 4, active: false },
  { label: '系统', count: 1, active: false },
]

const eventItems: EventItem[] = [
  { title: '车端巡检任务完成', desc: '主卧画面采集完成，任务状态已关闭。', time: '刚刚', icon: '巡', tags: ['任务：主卧巡检', '耗时：1分12秒'] },
  { title: '位置调整已完成', desc: '转向接近安全限位后，车端完成微调并恢复观察角度。', time: '刚刚', icon: '调', tags: ['安全守护：已处理', '定位：稳定'] },
  { title: '家庭事件流已更新', desc: '识别结果已同步到提醒中心，可在历史记录中查看。', time: '刚刚', icon: '更', tags: ['状态：已归档'] },
]

const algorithmNodes = [
  { label: '理解', title: '抽取目标', desc: '地点：主卧 · 对象：人员 · 动作：查看' },
  { label: '拆解', title: '生成任务链', desc: '前往、取景、识别、回传' },
  { label: '规划', title: '选择路径', desc: '结合地图连通性和安全约束' },
  { label: '调整', title: '局部重规划', desc: '转向接近限位时微调车身' },
  { label: '闭环', title: '同步事件', desc: '把识别结果写入事件中心' },
]

const constraints = ['避障距离', '转向限位', '定位质量', '画面清晰度']
const actions = ['出发', '通过走廊', '进入主卧', '调整朝向', '采集画面', '确认人员', '回传事件']
const decomposeStages = [
  { title: '明确目标', desc: '把“看看”转换为一次可确认的巡检任务' },
  { title: '拆成步骤', desc: '前往主卧、稳定画面、完成人员识别' },
  { title: '选择动作', desc: '按当前状态选择前进、转向和观察动作' },
  { title: '动态调整', desc: '遇到限位或视角偏差时微调位置' },
  { title: '形成结果', desc: '把识别结论同步回事件中心' },
]
const previewCards = [
  { label: '目标房间', value: '主卧' },
  { label: '车端状态', value: '在线' },
  { label: '识别能力', value: '人员' },
  { label: '回传方式', value: '事件' },
]

const algorithmProgress = computed(() => Math.min(100, 18 + activeAlgorithmIndex.value * 16 + activeActionIndex.value * 4))
const topStatusLabel = computed(() => {
  if (scene.value === 'event') return '结果已同步'
  if (scene.value === 'algorithm') return '算法回放'
  return isRunning.value ? '任务进行中' : '待命'
})
const topStatusActive = computed(() => isRunning.value || scene.value === 'event' || scene.value === 'algorithm')

function fillPreset(): void {
  inputText.value = PRESET_COMMAND
}

function startFlow(): void {
  if (!inputText.value.trim()) {
    inputText.value = PRESET_COMMAND
  }
  clearTimers()
  resetState()
  isRunning.value = true
  scene.value = 'command'
  liveTitle.value = '正在理解指令'
  liveCopy.value = '正在确认目标房间、人员识别需求和车端执行条件。'
  setStep('understand', 'active')

  schedule(800, () => {
    progress.value = 18
    setStep('understand', 'done')
    setStep('route', 'active')
    liveTitle.value = '路线生成中'
    liveCopy.value = '正在结合家庭地图选择前往主卧的路径。'
  })
  schedule(1700, () => {
    progress.value = 42
    setStep('route', 'done')
    setStep('safety', 'active')
    liveTitle.value = '安全检查'
    liveCopy.value = '电量、定位和通行空间均满足当前任务。'
  })
  schedule(2700, () => {
    progress.value = 72
    setStep('safety', 'done')
    setStep('dispatch', 'active')
    liveTitle.value = '准备出发'
    liveCopy.value = '动作序列已生成，等待车端确认。'
  })
  schedule(3800, enterResponseScene)
}

function enterResponseScene(): void {
  progress.value = 100
  setStep('dispatch', 'done')
  scene.value = 'response'
  liveTitle.value = '前往主卧'
  liveCopy.value = '小车已从客厅出发，正在沿规划路线前进。'
  driveProgress.value = 12
  nextTick(() => {
    playMedia('response-video', true)
  })
  schedule(900, () => playCommandAudio(true))
  schedule(3000, () => {
    driveProgress.value = 36
    liveCopy.value = '已通过客厅边缘，路线保持稳定。'
  })
  schedule(7600, () => {
    driveProgress.value = 66
    liveCopy.value = '接近主卧入口，正在平稳通过。'
  })
  schedule(12600, () => {
    driveProgress.value = 92
    liveCopy.value = '即将进入主卧，准备切换车端画面。'
  })
  schedule(16500, enterDualScene)
}

function enterDualScene(): void {
  scene.value = 'dual'
  liveTitle.value = '进入主卧'
  liveCopy.value = '车端画面与第三视角正在同步回传。'
  telemetry.value = [
    { label: '位置', value: '主卧入口' },
    { label: '行驶', value: '自适应' },
    { label: '定位', value: '稳定' },
    { label: '识别', value: '扫描中' },
  ]
  nextTick(() => {
    pauseMedia('response-video')
    playMedia('vehicle-video', true)
    playMedia('third-video', true)
  })
  schedule(8500, () => {
    liveTitle.value = '调整观察角度'
    liveCopy.value = '正在靠近合适取景位置。'
    telemetry.value[0].value = '主卧内'
    telemetry.value[3].value = '取景中'
  })
  schedule(20500, () => {
    showLimitNotice.value = true
    liveTitle.value = '安全微调'
    liveCopy.value = '转向角接近安全限位，正在微调车身位置。'
    telemetry.value[2].value = '局部重规划'
  })
  schedule(28500, () => {
    showLimitNotice.value = false
    liveTitle.value = '画面已稳定'
    liveCopy.value = '车端完成朝向调整，开始人员识别。'
    telemetry.value[3].value = '识别中'
  })
  schedule(37000, () => {
    liveTitle.value = '检测到人员'
    liveCopy.value = '已识别到马女士，正在同步事件中心。'
    telemetry.value[3].value = '马女士'
  })
  schedule(42000, enterEventScene)
}

function enterEventScene(): void {
  scene.value = 'event'
  showToast.value = true
  liveTitle.value = '任务完成'
  liveCopy.value = '主卧巡检结果已同步。'
  pauseMedia('vehicle-video')
  pauseMedia('third-video')
  schedule(5200, () => {
    showToast.value = false
    enterAlgorithmScene()
  })
}

function enterAlgorithmScene(): void {
  scene.value = 'algorithm'
  activeAlgorithmIndex.value = 0
  activeActionIndex.value = 0
  algorithmNodes.forEach((_, index) => {
    schedule(index * 1500, () => {
      activeAlgorithmIndex.value = index
      activeActionIndex.value = Math.min(actions.length - 1, index + 1)
    })
  })
  actions.forEach((_, index) => {
    schedule(7800 + index * 700, () => {
      activeActionIndex.value = index
    })
  })
}

function restartFlow(): void {
  clearTimers()
  pauseMedia('response-video')
  pauseMedia('vehicle-video')
  pauseMedia('third-video')
  pauseCommandAudio()
  resetState()
}

function resetState(): void {
  scene.value = 'command'
  isRunning.value = false
  progress.value = 0
  driveProgress.value = 0
  liveTitle.value = '等待指令'
  liveCopy.value = '选择预设指令后即可开始执行。'
  showLimitNotice.value = false
  showToast.value = false
  activeAlgorithmIndex.value = 0
  activeActionIndex.value = 0
  visibleSteps.value = visibleSteps.value.map(step => ({ ...step, status: 'pending' }))
  telemetry.value = [
    { label: '位置', value: '客厅 → 走廊' },
    { label: '行驶', value: '自适应' },
    { label: '定位', value: '稳定' },
    { label: '识别', value: '等待画面' },
  ]
}

function setStep(key: string, status: StepStatus): void {
  visibleSteps.value = visibleSteps.value.map(step => (
    step.key === key ? { ...step, status } : step
  ))
}

function schedule(delay: number, callback: () => void): void {
  timers.push(setTimeout(callback, delay))
}

function clearTimers(): void {
  while (timers.length > 0) {
    const timer = timers.pop()
    if (timer) clearTimeout(timer)
  }
}

function playMedia(id: string, restart = false): void {
  if (typeof document === 'undefined') return
  const media = getMediaElement(id)
  if (!media) return
  if (restart) media.currentTime = 0
  const result = media.play()
  if (result && typeof result.catch === 'function') {
    result.catch(() => undefined)
  }
}

function playCommandAudio(restart = false): void {
  if (typeof Audio === 'undefined') return
  if (!commandAudio) {
    commandAudio = new Audio('/static/showcase/bedroom-command.wav')
  }
  if (restart) commandAudio.currentTime = 0
  const result = commandAudio.play()
  if (result && typeof result.catch === 'function') {
    result.catch(() => undefined)
  }
}

function pauseCommandAudio(): void {
  if (!commandAudio) return
  commandAudio.pause()
}

function pauseMedia(id: string): void {
  if (typeof document === 'undefined') return
  const media = getMediaElement(id)
  if (!media) return
  media.pause()
}

function getMediaElement(id: string): HTMLMediaElement | null {
  const node = document.getElementById(id) as (HTMLElement & Partial<HTMLMediaElement>) | null
  if (!node) return null
  if (typeof node.play === 'function' && typeof node.pause === 'function') {
    return node as HTMLMediaElement
  }
  return node.querySelector?.('video,audio') as HTMLMediaElement | null
}

onBeforeUnmount(() => {
  clearTimers()
  pauseCommandAudio()
})
</script>

<style scoped>
.showcase-page {
  position: fixed;
  inset: 0;
  z-index: 3000;
  min-height: 100vh;
  box-sizing: border-box;
  padding: 24px;
  overflow: hidden;
  color: #1d1d1f;
  background:
    radial-gradient(circle at 12% 14%, rgba(0, 122, 255, 0.12), transparent 28%),
    radial-gradient(circle at 82% 4%, rgba(52, 199, 89, 0.1), transparent 26%),
    #f4f6fb;
}

.topbar,
.brand,
.topbar-status,
.scene,
.card-head,
.algorithm-header,
.telemetry-row,
.route-points {
  display: flex;
  align-items: center;
}

.topbar {
  justify-content: space-between;
  height: 68px;
  margin-bottom: 20px;
}

.brand {
  gap: 14px;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 16px;
  color: #fff;
  background: linear-gradient(135deg, #007aff, #5ac8fa);
  font-size: 22px;
  font-weight: 900;
  box-shadow: 0 16px 30px rgba(0, 122, 255, 0.24);
}

.brand-name,
.brand-subtitle,
.eyebrow,
.hero-title,
.hero-copy,
.prompt-label,
.prompt-text,
.section-label,
.section-title,
.step-title,
.step-desc,
.caption-title,
.caption-subtitle,
.panel-copy,
.metric-value,
.metric-label,
.video-label,
.person-name,
.person-desc,
.event-title,
.event-desc,
.toast-title,
.toast-copy,
.node-label,
.node-title,
.node-desc {
  display: block;
}

.brand-name {
  font-size: 20px;
  line-height: 24px;
  font-weight: 900;
}

.brand-subtitle {
  margin-top: 3px;
  color: #606a78;
  font-size: 13px;
}

.topbar-status {
  gap: 12px;
}

.status-pill,
.ghost-button,
.primary-button,
.progress-chip,
.success-badge,
.constraint-chip {
  border-radius: 999px;
  font-weight: 800;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 9px 13px;
  color: #606a78;
  background: rgba(120, 120, 128, 0.12);
  font-size: 13px;
}

.status-pill--active {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.ghost-button,
.primary-button {
  border: 0;
  font-size: 15px;
}

.ghost-button {
  height: 40px;
  padding: 0 16px;
  color: #007aff;
  background: rgba(0, 122, 255, 0.1);
}

.primary-button {
  height: 48px;
  padding: 0 22px;
  color: #fff;
  background: #007aff;
  box-shadow: 0 14px 28px rgba(0, 122, 255, 0.24);
}

.ghost-button::after,
.primary-button::after {
  border: 0;
}

.scene {
  position: relative;
  height: calc(100vh - 112px);
  gap: 22px;
}

.scene--command {
  align-items: stretch;
}

.command-card,
.workflow-card,
.side-panel,
.mission-panel,
.event-center,
.algorithm-board,
.video-shell {
  box-sizing: border-box;
  border: 1px solid rgba(60, 60, 67, 0.1);
  border-radius: 32px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.09);
}

.command-card {
  flex: 1.05;
  padding: 42px;
}

.workflow-card {
  width: 520px;
  padding: 28px;
}

.eyebrow,
.section-label,
.prompt-label,
.node-label {
  color: #007aff;
  font-size: 12px;
  font-weight: 900;
  letter-spacing: 0.08em;
}

.hero-title {
  margin-top: 10px;
  color: #1d1d1f;
  font-size: 48px;
  line-height: 58px;
  font-weight: 900;
}

.hero-copy,
.panel-copy {
  max-width: 620px;
  margin-top: 14px;
  color: #606a78;
  font-size: 18px;
  line-height: 30px;
}

.prompt-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 42px;
  padding: 24px;
  border: 1px solid rgba(0, 122, 255, 0.18);
  border-radius: 26px;
  background: linear-gradient(135deg, rgba(0, 122, 255, 0.1), rgba(90, 200, 250, 0.08));
  cursor: pointer;
}

.prompt-text {
  margin-top: 8px;
  font-size: 28px;
  line-height: 36px;
  font-weight: 900;
}

.prompt-arrow {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  color: #fff;
  background: #007aff;
  text-align: center;
  line-height: 48px;
  font-size: 26px;
  font-weight: 900;
}

.composer {
  display: flex;
  gap: 12px;
  margin-top: 30px;
}

.command-input {
  flex: 1;
  height: 48px;
  box-sizing: border-box;
  padding: 0 18px;
  border-radius: 18px;
  color: #1d1d1f;
  background: #eef2f8;
  font-size: 17px;
}

.card-head,
.event-header,
.algorithm-header {
  justify-content: space-between;
  gap: 18px;
}

.section-title {
  margin-top: 6px;
  font-size: 24px;
  line-height: 31px;
  font-weight: 900;
}

.progress-chip,
.success-badge {
  padding: 9px 14px;
  color: #005ecb;
  background: rgba(0, 122, 255, 0.12);
  font-size: 14px;
}

.success-badge {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.workflow-list {
  margin-top: 24px;
}

.workflow-step {
  display: flex;
  gap: 14px;
  padding: 16px 0;
  border-bottom: 1px solid rgba(60, 60, 67, 0.1);
}

.workflow-step:last-child {
  border-bottom: 0;
}

.step-marker,
.event-dot,
.action-dot {
  flex: 0 0 auto;
  border-radius: 50%;
}

.step-marker {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  color: #8e8e93;
  background: rgba(120, 120, 128, 0.14);
  font-weight: 900;
}

.workflow-step--active .step-marker {
  color: #007aff;
  background: rgba(0, 122, 255, 0.14);
  animation: pulse 1.2s infinite;
}

.workflow-step--done .step-marker {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.step-title {
  font-size: 17px;
  font-weight: 900;
}

.step-desc {
  margin-top: 4px;
  color: #606a78;
  font-size: 14px;
  line-height: 21px;
}

.scene--response,
.scene--event,
.scene--algorithm {
  align-items: stretch;
}

.scene--dual {
  align-items: stretch;
  flex-direction: column;
  justify-content: flex-start;
}

.video-shell {
  position: relative;
  overflow: hidden;
  background: #0f172a;
}

.video-shell--large {
  flex: 1;
}

.video {
  width: 100%;
  height: 100%;
  object-fit: cover;
  background: #0f172a;
}

.video-gradient {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.1), rgba(15, 23, 42, 0.68));
  pointer-events: none;
}

.video-caption {
  position: absolute;
  left: 28px;
  bottom: 92px;
  color: #fff;
}

.caption-title {
  font-size: 34px;
  line-height: 42px;
  font-weight: 900;
}

.caption-subtitle {
  margin-top: 6px;
  color: rgba(255, 255, 255, 0.78);
  font-size: 16px;
}

.route-board {
  position: absolute;
  left: 28px;
  right: 28px;
  bottom: 28px;
  padding: 16px;
  border-radius: 20px;
  background: rgba(15, 23, 42, 0.55);
  backdrop-filter: blur(16px);
}

.route-line {
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.22);
}

.route-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #34c759, #5ac8fa);
  transition: width 1s ease;
}

.route-points {
  justify-content: space-between;
  margin-top: 10px;
  color: rgba(255, 255, 255, 0.82);
  font-size: 13px;
}

.side-panel,
.mission-panel {
  width: 410px;
  padding: 28px;
}

.scene--dual .mission-panel {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr) 520px;
  align-items: center;
  width: auto;
  min-height: 138px;
  padding: 20px 24px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 14px;
  margin-top: 26px;
}

.metric-card,
.signal-card,
.telemetry-row,
.person-card,
.event-row,
.command-node,
.decompose-card,
.action-card,
.preview-card {
  border-radius: 22px;
  background: #f4f6fb;
}

.preview-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-top: 36px;
}

.preview-card {
  padding: 20px;
}

.preview-value,
.preview-label {
  display: block;
}

.preview-value {
  color: #1d1d1f;
  font-size: 24px;
  line-height: 31px;
  font-weight: 900;
}

.preview-label {
  margin-top: 6px;
  color: #606a78;
  font-size: 13px;
}

.metric-card {
  padding: 18px;
}

.metric-value {
  color: #007aff;
  font-size: 30px;
  font-weight: 900;
}

.metric-label {
  margin-top: 5px;
  color: #606a78;
  font-size: 13px;
}

.dual-main {
  display: flex;
  flex: 0 0 auto;
  justify-content: center;
  align-items: center;
  min-height: 0;
  gap: 18px;
}

.dual-video {
  height: min(620px, calc(100vh - 320px));
  min-height: 0;
}

.dual-video--vehicle {
  aspect-ratio: 33 / 32;
}

.dual-video--third {
  aspect-ratio: 37 / 21;
}

.dual-video .video {
  object-fit: contain;
}

.video-label {
  position: absolute;
  left: 18px;
  top: 18px;
  z-index: 3;
  padding: 8px 12px;
  border-radius: 999px;
  color: #fff;
  background: rgba(15, 23, 42, 0.58);
  font-size: 13px;
  font-weight: 900;
}

.signal-card {
  margin-top: 24px;
  padding: 18px;
  color: #005ecb;
  background: rgba(0, 122, 255, 0.1);
  font-size: 16px;
  line-height: 25px;
  font-weight: 800;
}

.signal-card--warning {
  color: #8a5a00;
  background: rgba(255, 149, 0, 0.16);
}

.telemetry-list {
  margin-top: 18px;
}

.scene--dual .telemetry-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 0;
}

.telemetry-row {
  justify-content: space-between;
  margin-bottom: 10px;
  padding: 14px 16px;
  color: #606a78;
  font-size: 14px;
}

.scene--dual .telemetry-row {
  margin-bottom: 0;
}

.telemetry-row text:last-child {
  color: #1d1d1f;
  font-weight: 900;
}

.event-center,
.algorithm-board {
  width: 100%;
  height: 100%;
  padding: 34px;
}

.event-page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.event-page-title {
  color: #1d1d1f;
  font-size: 36px;
  line-height: 44px;
  font-weight: 900;
}

.event-read-btn,
.event-action-btn {
  margin: 0;
  border: 0;
  border-radius: 999px;
  color: #007aff;
  background: rgba(0, 122, 255, 0.1);
  font-size: 14px;
  font-weight: 800;
}

.event-read-btn {
  height: 40px;
  padding: 0 18px;
}

.event-action-btn {
  height: 34px;
  padding: 0 14px;
}

.event-read-btn::after,
.event-action-btn::after {
  border: 0;
}

.event-filter-bar {
  display: flex;
  gap: 12px;
  margin-top: 24px;
  padding: 6px;
  border-radius: 22px;
  background: rgba(120, 120, 128, 0.1);
}

.event-filter {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-width: 88px;
  justify-content: center;
  padding: 11px 14px;
  border-radius: 18px;
  color: #606a78;
  font-size: 15px;
  font-weight: 800;
}

.event-filter--active {
  color: #007aff;
  background: #fff;
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.07);
}

.event-filter-count {
  min-width: 22px;
  height: 22px;
  border-radius: 999px;
  color: inherit;
  background: rgba(0, 122, 255, 0.12);
  text-align: center;
  line-height: 22px;
  font-size: 12px;
}

.event-notification-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin-top: 24px;
}

.event-notification {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 20px;
  border: 1px solid rgba(60, 60, 67, 0.08);
  border-radius: 24px;
  background: #fff;
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.05);
}

.event-notification--unread {
  border-color: rgba(0, 122, 255, 0.16);
  background: linear-gradient(135deg, rgba(0, 122, 255, 0.08), rgba(255, 255, 255, 0.96));
}

.notification-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex: 0 0 auto;
  border-radius: 50%;
  color: #007aff;
  background: rgba(0, 122, 255, 0.12);
  font-size: 15px;
  font-weight: 900;
}

.notification-icon--success {
  color: #fff;
  background: #34c759;
}

.notification-content {
  flex: 1;
  min-width: 0;
}

.notification-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.notification-title {
  color: #1d1d1f;
  font-size: 17px;
  line-height: 24px;
  font-weight: 900;
}

.notification-time {
  flex: 0 0 auto;
  color: #8e8e93;
  font-size: 13px;
}

.notification-message {
  display: block;
  margin-top: 7px;
  color: #606a78;
  font-size: 15px;
  line-height: 23px;
}

.notification-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}

.meta-tag {
  padding: 6px 10px;
  border-radius: 999px;
  color: #606a78;
  background: rgba(120, 120, 128, 0.11);
  font-size: 12px;
  font-weight: 700;
}

.notification-actions {
  flex: 0 0 auto;
}

.toast-card {
  position: fixed;
  right: 34px;
  bottom: 34px;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 14px;
  width: 360px;
  padding: 18px;
  border: 1px solid rgba(52, 199, 89, 0.2);
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow: 0 22px 56px rgba(15, 23, 42, 0.18);
  animation: toastIn 0.45s ease both;
}

.toast-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  color: #fff;
  background: #34c759;
  font-weight: 900;
}

.toast-title {
  font-size: 16px;
  font-weight: 900;
}

.toast-copy {
  margin-top: 4px;
  color: #606a78;
  font-size: 13px;
}

.algorithm-grid {
  display: grid;
  grid-template-columns: 1.05fr 1.1fr 0.85fr;
  gap: 20px;
  margin-top: 28px;
  height: calc(100% - 116px);
}

.command-chain,
.action-timeline {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.command-node {
  position: relative;
  padding: 16px;
  border: 1px solid transparent;
  opacity: 0.58;
  transition: transform 0.35s ease, opacity 0.35s ease, border-color 0.35s ease, background 0.35s ease;
}

.command-node--input,
.command-node--active {
  opacity: 1;
  border-color: rgba(0, 122, 255, 0.18);
  background: rgba(0, 122, 255, 0.08);
  transform: translateX(6px);
}

.node-title {
  margin-top: 6px;
  font-size: 18px;
  font-weight: 900;
}

.node-desc {
  margin-top: 5px;
  color: #606a78;
  font-size: 13px;
  line-height: 19px;
}

.decompose-card,
.action-card {
  padding: 22px;
}

.decompose-flow {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 22px;
}

.decompose-stage {
  position: relative;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border: 1px solid rgba(60, 60, 67, 0.08);
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.72);
  opacity: 0.56;
  transform: translateX(0);
  transition: opacity 0.35s ease, transform 0.35s ease, border-color 0.35s ease, background 0.35s ease;
}

.decompose-stage::after {
  position: absolute;
  left: 34px;
  top: calc(100% + 1px);
  width: 2px;
  height: 12px;
  background: rgba(0, 122, 255, 0.18);
  content: '';
}

.decompose-stage:last-child::after {
  display: none;
}

.decompose-stage--active {
  border-color: rgba(0, 122, 255, 0.22);
  background: rgba(0, 122, 255, 0.08);
  opacity: 1;
  transform: translateX(8px);
}

.stage-index {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  flex: 0 0 auto;
  border-radius: 50%;
  color: #007aff;
  background: #fff;
  font-size: 15px;
  font-weight: 900;
  box-shadow: 0 8px 18px rgba(15, 23, 42, 0.06);
}

.stage-title,
.stage-desc {
  display: block;
}

.stage-title {
  color: #1d1d1f;
  font-size: 17px;
  line-height: 24px;
  font-weight: 900;
}

.stage-desc {
  margin-top: 4px;
  color: #606a78;
  font-size: 13px;
  line-height: 19px;
}

.constraint-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 18px;
}

.constraint-chip {
  padding: 9px 12px;
  color: #005ecb;
  background: rgba(0, 122, 255, 0.1);
  font-size: 13px;
}

.action-card {
  min-width: 0;
}

.action-timeline {
  margin-top: 18px;
}

.action-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  border-radius: 16px;
  color: #8e8e93;
  font-size: 15px;
  font-weight: 800;
  transition: background 0.3s ease, color 0.3s ease, transform 0.3s ease;
}

.action-item--active {
  color: #1d1d1f;
  background: rgba(52, 199, 89, 0.12);
  transform: translateX(4px);
}

.action-dot {
  width: 10px;
  height: 10px;
  background: currentColor;
}

.scene-enter-active,
.scene-leave-active {
  transition: opacity 0.42s ease, transform 0.42s ease, filter 0.42s ease;
}

.scene-enter-from {
  opacity: 0;
  transform: translateY(22px) scale(0.985);
  filter: blur(8px);
}

.scene-leave-to {
  opacity: 0;
  transform: translateY(-16px) scale(0.99);
  filter: blur(6px);
}

.focus-in {
  animation: focusIn 0.65s ease both;
}

.slide-up {
  animation: slideUp 0.72s ease both;
}

.zoom-in {
  animation: zoomIn 0.6s ease both;
}

.expand-in {
  animation: expandIn 0.58s ease both;
}

.stagger-a {
  animation: slideUp 0.58s ease both;
}

.stagger-b {
  animation: slideUp 0.58s ease 0.12s both;
}

@keyframes focusIn {
  from {
    opacity: 0;
    transform: translateX(-18px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

@keyframes slideUp {
  from {
    opacity: 0;
    transform: translateY(24px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes zoomIn {
  from {
    opacity: 0;
    transform: scale(0.96);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

@keyframes expandIn {
  from {
    opacity: 0;
    transform: scale(0.96) translateY(18px);
  }
  to {
    opacity: 1;
    transform: scale(1) translateY(0);
  }
}

@keyframes pulse {
  0% {
    box-shadow: 0 0 0 0 rgba(0, 122, 255, 0.25);
  }
  100% {
    box-shadow: 0 0 0 16px rgba(0, 122, 255, 0);
  }
}

@keyframes toastIn {
  from {
    opacity: 0;
    transform: translateY(16px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
