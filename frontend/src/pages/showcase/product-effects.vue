<template>
  <view class="effects-page">
    <view class="ambient ambient--blue" />
    <view class="ambient ambient--green" />

    <view class="shell">
      <view class="brand-bar">
        <view class="brand">
          <view class="brand-mark">巡</view>
          <view>
            <text class="brand-name">智巡 ZhiXun</text>
            <text class="brand-subtitle">家庭智能巡检系统</text>
          </view>
        </view>
        <view class="status-group">
          <view class="status-pill">
            <view class="status-dot" />
            <text>设备在线</text>
          </view>
          <view class="status-pill status-pill--soft">家庭空间 · 主卧巡检</view>
        </view>
      </view>

      <view v-if="currentShot === 'gallery'" class="shot shot--gallery">
        <view class="gallery-hero glass-card">
          <text class="eyebrow">Product Showcase</text>
          <text class="hero-title">让家庭巡检变得自然、可信、可追踪</text>
          <text class="hero-copy">
            智巡把自然语言指令、车端感知、事件通知和算法规划整合到统一的应用体验中，
            用户只需要说出目标，系统会完成路径规划、执行反馈和结果闭环。
          </text>
          <view class="hero-actions">
            <view class="primary-action">查看主卧是否有人</view>
            <view class="secondary-action">巡检记录 142 次</view>
          </view>
          <view class="hero-metrics">
            <view v-for="metric in heroMetrics" :key="metric.label" class="hero-metric">
              <text class="metric-value">{{ metric.value }}</text>
              <text class="metric-label">{{ metric.label }}</text>
            </view>
          </view>
        </view>

        <view class="feature-board">
          <view v-for="feature in featureCards" :key="feature.title" class="feature-card glass-card">
            <view class="feature-icon">{{ feature.icon }}</view>
            <text class="feature-title">{{ feature.title }}</text>
            <text class="feature-copy">{{ feature.copy }}</text>
            <view class="feature-progress">
              <view class="feature-progress__fill" :style="{ width: feature.progress + '%' }" />
            </view>
          </view>
        </view>

        <view class="phone-stack">
          <view class="phone-frame phone-frame--front">
            <view class="phone-screen">
              <view class="mini-header">
                <text>指令中心</text>
                <view class="mini-dot" />
              </view>
              <view class="mini-chat mini-chat--user">看看主卧中有没有人</view>
              <view class="mini-chat mini-chat--ai">已规划：前往主卧 → 调整视角 → 识别人员</view>
              <view class="mini-workflow">
                <view v-for="step in miniSteps" :key="step" class="mini-step">
                  <view class="mini-step__dot" />
                  <text>{{ step }}</text>
                </view>
              </view>
            </view>
          </view>
          <view class="phone-frame phone-frame--back">
            <view class="phone-screen phone-screen--camera">
              <view class="camera-card">
                <video class="camera-video" src="/static/showcase/vehicle-view-cropped.mp4" autoplay muted loop playsinline webkit-playsinline />
              </view>
              <view class="mini-event">
                <text>主卧人员识别完成</text>
                <text>检测到马女士 · 可信度 96%</text>
              </view>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="currentShot === 'dashboard'" class="shot shot--dashboard">
        <view class="dashboard-left">
          <view class="section-title-row">
            <view>
              <text class="eyebrow">Home Dashboard</text>
              <text class="page-title">首页看板</text>
            </view>
            <view class="live-chip">实时同步</view>
          </view>

          <view class="robot-card glass-card">
            <view class="robot-orbit">
              <view class="orbit-ring orbit-ring--one" />
              <view class="orbit-ring orbit-ring--two" />
              <view class="robot-core">车</view>
            </view>
            <view class="robot-copy">
              <text class="robot-name">ZhiXun FS32</text>
              <text class="robot-desc">正在执行主卧巡检任务，定位质量稳定，传感器状态正常。</text>
              <view class="battery-row">
                <view class="battery-track"><view class="battery-fill" /></view>
                <text>86% 电量</text>
              </view>
            </view>
            <view class="robot-state">巡检中</view>
          </view>

          <view class="quick-grid">
            <view v-for="action in quickActions" :key="action.title" class="quick-card glass-card">
              <text class="quick-icon">{{ action.icon }}</text>
              <text class="quick-title">{{ action.title }}</text>
              <text class="quick-desc">{{ action.desc }}</text>
            </view>
          </view>
        </view>

        <view class="dashboard-right">
          <view class="chart-card glass-card">
            <view class="chart-head">
              <view>
                <text class="chart-label">最近 24 小时</text>
                <text class="chart-title">巡检完成趋势</text>
              </view>
              <view class="chart-trend">+18%</view>
            </view>
            <view class="line-chart">
              <svg viewBox="0 0 640 220" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="lineArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stop-color="#2f80ed" stop-opacity="0.26" />
                    <stop offset="100%" stop-color="#2f80ed" stop-opacity="0" />
                  </linearGradient>
                </defs>
                <path d="M0 172 C90 132 105 148 178 106 C252 63 298 97 360 74 C438 45 493 76 558 38 C596 16 620 25 640 18 L640 220 L0 220 Z" fill="url(#lineArea)" />
                <path d="M0 172 C90 132 105 148 178 106 C252 63 298 97 360 74 C438 45 493 76 558 38 C596 16 620 25 640 18" fill="none" stroke="#2f80ed" stroke-width="8" stroke-linecap="round" />
              </svg>
            </view>
          </view>

          <view class="status-grid">
            <view v-for="item in dashboardStats" :key="item.label" class="stat-card glass-card">
              <text class="stat-value">{{ item.value }}</text>
              <text class="stat-label">{{ item.label }}</text>
              <text class="stat-hint">{{ item.hint }}</text>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="currentShot === 'command'" class="shot shot--command">
        <view class="command-panel glass-card">
          <text class="eyebrow">Command Center</text>
          <text class="page-title">用一句话安排任务</text>
          <text class="page-copy">输入家庭场景目标，智巡会将需求拆解为用户可理解的任务步骤。</text>

          <view class="chat-list">
            <view class="chat-row chat-row--user">
              <view class="avatar">你</view>
              <view class="bubble">看看主卧中有没有人</view>
            </view>
            <view class="chat-row">
              <view class="avatar avatar--bot">巡</view>
              <view class="bubble bubble--bot">已收到指令，正在生成巡检任务并检查车端状态。</view>
            </view>
          </view>

          <view class="composer">
            <text>看看主卧中有没有人</text>
            <view class="send-button">发送</view>
          </view>
        </view>

        <view class="workflow-panel glass-card">
          <view class="workflow-head">
            <view>
              <text class="eyebrow">Visible Workflow</text>
              <text class="panel-title">用户可见执行链路</text>
            </view>
            <view class="progress-ring">72%</view>
          </view>
          <view class="workflow-list">
            <view v-for="step in commandSteps" :key="step.title" class="workflow-step" :class="`workflow-step--${step.status}`">
              <view class="step-marker">{{ step.status === 'done' ? '✓' : step.status === 'active' ? '•' : '' }}</view>
              <view>
                <text class="step-title">{{ step.title }}</text>
                <text class="step-desc">{{ step.desc }}</text>
              </view>
              <text class="step-time">{{ step.time }}</text>
            </view>
          </view>
        </view>
      </view>

      <view v-else-if="currentShot === 'live'" class="shot shot--live">
        <view class="live-main glass-card">
          <view class="live-top">
            <view>
              <text class="eyebrow">Vehicle Camera</text>
              <text class="page-title">车端拍照与巡检视角</text>
            </view>
            <view class="record-chip"><view class="record-dot" /> 画面回传中</view>
          </view>
          <view class="live-view">
            <video class="live-video" src="/static/showcase/vehicle-view-cropped.mp4" autoplay muted loop playsinline webkit-playsinline />
            <view class="live-overlay live-overlay--top">主卧门口 · 视角校准</view>
            <view class="capture-button"><view /></view>
          </view>
        </view>

        <view class="live-side">
          <view class="capture-card glass-card">
            <text class="panel-title">本次采集</text>
            <view class="capture-preview">
              <video src="/static/showcase/third-view-cropped.mp4" autoplay muted loop playsinline webkit-playsinline />
            </view>
            <view class="capture-meta">
              <view><text>空间</text><text>主卧</text></view>
              <view><text>画面质量</text><text>清晰</text></view>
              <view><text>回传延迟</text><text>稳定</text></view>
            </view>
          </view>
          <view class="control-grid">
            <view v-for="control in cameraControls" :key="control" class="control-button glass-card">{{ control }}</view>
          </view>
        </view>
      </view>

      <view v-else-if="currentShot === 'events'" class="shot shot--events">
        <view class="event-center glass-card">
          <view class="event-header">
            <view>
              <text class="eyebrow">Event Center</text>
              <text class="page-title">事件中心</text>
            </view>
            <view class="read-button">全部已读</view>
          </view>
          <view class="filter-row">
            <view v-for="filter in eventFilters" :key="filter.label" class="filter-chip" :class="{ active: filter.active }">
              {{ filter.label }}<text v-if="filter.count">{{ filter.count }}</text>
            </view>
          </view>
          <view class="event-list">
            <view v-for="event in richEvents" :key="event.title" class="event-item" :class="{ unread: event.unread }">
              <view class="event-icon">{{ event.icon }}</view>
              <view class="event-content">
                <view class="event-title-row">
                  <text class="event-title">{{ event.title }}</text>
                  <text class="event-time">{{ event.time }}</text>
                </view>
                <text class="event-desc">{{ event.desc }}</text>
                <view class="tag-row">
                  <text v-for="tag in event.tags" :key="tag" class="tag">{{ tag }}</text>
                </view>
              </view>
              <view class="event-action">查看</view>
            </view>
          </view>
        </view>

        <view class="toast-card">
          <view class="toast-icon">✓</view>
          <view>
            <text class="toast-title">主卧巡检完成</text>
            <text class="toast-copy">检测到马女士，事件已同步到家庭记录。</text>
          </view>
        </view>
      </view>

      <view v-else class="shot shot--algorithm">
        <view class="algorithm-left glass-card">
          <text class="eyebrow">Algorithm Workflow</text>
          <text class="page-title">从模糊指令到动作序列</text>
          <text class="page-copy">系统将家庭语义、空间约束、车端状态与视觉结果融合，形成可执行、可追踪、可回滚的动作链路。</text>

          <view class="pipeline">
            <view v-for="node in pipelineNodes" :key="node.title" class="pipeline-node" :class="`pipeline-node--${node.tone}`">
              <view class="node-index">{{ node.index }}</view>
              <view>
                <text class="node-title">{{ node.title }}</text>
                <text class="node-desc">{{ node.desc }}</text>
              </view>
            </view>
          </view>
        </view>

        <view class="algorithm-right">
          <view class="topology glass-card">
            <view class="topology-layer topology-layer--input">
              <view class="topology-node">用户指令</view>
              <view class="topology-node">家庭空间</view>
              <view class="topology-node">车端状态</view>
            </view>
            <view class="topology-arrow">↓</view>
            <view class="topology-layer topology-layer--engine">
              <view class="engine-node">语义理解</view>
              <view class="engine-node">任务规划</view>
              <view class="engine-node">局部重规划</view>
            </view>
            <view class="topology-arrow">↓</view>
            <view class="topology-layer topology-layer--output">
              <view class="topology-node">动作序列</view>
              <view class="topology-node">视觉识别</view>
              <view class="topology-node">事件闭环</view>
            </view>
          </view>

          <view class="sequence-card glass-card">
            <text class="panel-title">动作序列</text>
            <view class="sequence-list">
              <view v-for="item in actionSequence" :key="item" class="sequence-item">
                <view class="sequence-dot" />
                <text>{{ item }}</text>
              </view>
            </view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

type Shot = 'gallery' | 'dashboard' | 'command' | 'live' | 'events' | 'algorithm'

const currentShot = ref<Shot>('gallery')

const heroMetrics = [
  { value: '96%', label: '人员识别可信度' },
  { value: '142', label: '本月巡检完成' },
  { value: '24h', label: '家庭状态守护' },
]

const featureCards = [
  { icon: '⌘', title: '指令中心', copy: '一句话生成车端任务，展示用户可见工作流。', progress: 86 },
  { icon: '◉', title: '车端视角', copy: '实时画面回传，支持拍照、状态确认和空间巡检。', progress: 78 },
  { icon: '✓', title: '事件中心', copy: '异常、识别、任务结果统一沉淀，形成闭环记录。', progress: 92 },
  { icon: '◎', title: '算法框架', copy: '语义理解、任务拆解、动态规划和局部重规划。', progress: 81 },
]

const miniSteps = ['理解地点与目标', '生成巡检路线', '回传识别结果']

const quickActions = [
  { icon: '🏠', title: '全屋巡检', desc: '按空间顺序完成检查' },
  { icon: '📷', title: '远程拍照', desc: '打开车端视角并回传照片' },
  { icon: '🛡', title: '安全守护', desc: '检测异常并推送通知' },
]

const dashboardStats = [
  { value: '92%', label: '任务完成率', hint: '较上周提升 6%' },
  { value: '3', label: '在线设备', hint: '车端、后台、移动端' },
  { value: '18', label: '今日事件', hint: '均已同步记录' },
  { value: '低', label: '风险等级', hint: '家庭状态稳定' },
]

const commandSteps = [
  { title: '理解需求', desc: '识别目标：确认主卧是否有人', status: 'done', time: '刚刚' },
  { title: '规划路线', desc: '选择客厅到主卧的安全通行路径', status: 'done', time: '+2 秒' },
  { title: '执行巡检', desc: '车端前往主卧并进行视角调整', status: 'active', time: '+8 秒' },
  { title: '回传结果', desc: '人员识别完成后写入事件中心', status: 'pending', time: '等待中' },
]

const cameraControls = ['拍照', '录制', '补光', '归位']

const eventFilters = [
  { label: '全部', count: 18, active: true },
  { label: '未读', count: 2, active: false },
  { label: '设备', count: 5, active: false },
  { label: '巡检', count: 9, active: false },
  { label: '系统', count: 4, active: false },
]

const richEvents = [
  {
    icon: '✓',
    title: '主卧人员识别完成',
    desc: '检测到马女士，主卧状态已更新。',
    time: '刚刚',
    tags: ['位置：主卧', '可信度：96%', '来源：智巡小车'],
    unread: true,
  },
  {
    icon: '↻',
    title: '事件流自动重试成功',
    desc: '事件中心短暂重连后恢复同步，任务结果已补齐。',
    time: '2 分钟前',
    tags: ['重试 1 次', '耗时 1.6 秒', '状态：已恢复'],
    unread: true,
  },
  {
    icon: '◉',
    title: '车端画面采集完成',
    desc: '主卧入口画面已保存，可在任务详情中查看。',
    time: '5 分钟前',
    tags: ['画面清晰', '空间：主卧'],
    unread: false,
  },
]

const pipelineNodes = [
  { index: '01', title: '语义理解', desc: '抽取地点、对象、动作与约束', tone: 'blue' },
  { index: '02', title: '任务拆解', desc: '拆成前往、观察、识别、回传步骤', tone: 'green' },
  { index: '03', title: '动态规划', desc: '结合车端状态选择安全动作序列', tone: 'purple' },
  { index: '04', title: '事件闭环', desc: '将识别结果同步到事件中心和家庭记录', tone: 'orange' },
]

const actionSequence = ['定位主卧入口', '前往目标空间', '调整车端朝向', '采集画面', '识别人脸', '写入事件中心']

onMounted(() => {
  if (typeof window === 'undefined') return
  const match = window.location.href.match(/[?&]shot=([^&#]+)/)
  const value = decodeURIComponent(match?.[1] || '')
  if (['gallery', 'dashboard', 'command', 'live', 'events', 'algorithm'].includes(value)) {
    currentShot.value = value as Shot
  }
})
</script>

<style scoped>
.effects-page {
  position: fixed;
  inset: 0;
  z-index: 3000;
  min-height: 100vh;
  overflow: hidden;
  color: #14213d;
  background:
    radial-gradient(circle at 18% 12%, rgba(47, 128, 237, 0.16), transparent 34%),
    radial-gradient(circle at 84% 82%, rgba(18, 184, 134, 0.15), transparent 32%),
    linear-gradient(135deg, #f8fbff 0%, #eef5ff 48%, #f7fbf6 100%);
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", sans-serif;
}

.ambient {
  position: absolute;
  border-radius: 999px;
  filter: blur(12px);
  opacity: 0.8;
  pointer-events: none;
}

.ambient--blue {
  left: 110px;
  top: 96px;
  width: 460px;
  height: 460px;
  background: rgba(47, 128, 237, 0.10);
}

.ambient--green {
  right: 140px;
  bottom: 64px;
  width: 520px;
  height: 520px;
  background: rgba(18, 184, 134, 0.12);
}

.shell {
  position: relative;
  width: 100%;
  height: 100vh;
  box-sizing: border-box;
  padding: 44px 56px 52px;
}

.brand-bar,
.brand,
.status-group,
.hero-actions,
.hero-metrics,
.section-title-row,
.chart-head,
.workflow-head,
.live-top,
.event-header,
.filter-row,
.event-title-row {
  display: flex;
  align-items: center;
}

.brand-bar {
  justify-content: space-between;
  margin-bottom: 34px;
}

.brand {
  gap: 14px;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 54px;
  height: 54px;
  border-radius: 18px;
  color: #fff;
  font-size: 26px;
  font-weight: 800;
  background: linear-gradient(135deg, #2f80ed, #12b886);
  box-shadow: 0 18px 40px rgba(47, 128, 237, 0.22);
}

.brand-name,
.brand-subtitle,
.eyebrow,
.hero-title,
.hero-copy,
.metric-value,
.metric-label,
.feature-title,
.feature-copy,
.page-title,
.page-copy,
.panel-title,
.robot-name,
.robot-desc,
.quick-title,
.quick-desc,
.chart-label,
.chart-title,
.stat-value,
.stat-label,
.stat-hint,
.step-title,
.step-desc,
.step-time,
.event-title,
.event-desc,
.event-time,
.toast-title,
.toast-copy,
.node-title,
.node-desc {
  display: block;
}

.brand-name {
  font-size: 24px;
  line-height: 30px;
  font-weight: 800;
  letter-spacing: 0.2px;
}

.brand-subtitle {
  margin-top: 2px;
  color: #667085;
  font-size: 14px;
}

.status-group {
  gap: 12px;
}

.status-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 16px;
  border: 1px solid rgba(47, 128, 237, 0.14);
  border-radius: 999px;
  color: #175cd3;
  font-size: 14px;
  font-weight: 700;
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(18px);
}

.status-pill--soft {
  color: #475467;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #12b886;
  box-shadow: 0 0 0 6px rgba(18, 184, 134, 0.13);
}

.shot {
  height: calc(100vh - 140px);
}

.glass-card {
  border: 1px solid rgba(255, 255, 255, 0.72);
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 24px 70px rgba(16, 24, 40, 0.10);
  backdrop-filter: blur(22px);
}

.eyebrow {
  color: #2f80ed;
  font-size: 13px;
  line-height: 18px;
  font-weight: 800;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.hero-title {
  margin-top: 18px;
  max-width: 720px;
  color: #101828;
  font-size: 58px;
  line-height: 1.06;
  font-weight: 900;
  letter-spacing: -2.4px;
}

.hero-copy,
.page-copy {
  margin-top: 18px;
  max-width: 700px;
  color: #667085;
  font-size: 20px;
  line-height: 1.75;
}

.shot--gallery {
  display: grid;
  grid-template-columns: minmax(0, 0.96fr) minmax(0, 0.96fr) 430px;
  gap: 24px;
  align-items: stretch;
}

.gallery-hero {
  padding: 44px;
  border-radius: 36px;
}

.hero-actions {
  gap: 14px;
  margin-top: 34px;
}

.primary-action,
.secondary-action {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 48px;
  padding: 0 22px;
  border-radius: 18px;
  font-size: 15px;
  font-weight: 800;
}

.primary-action {
  color: #fff;
  background: linear-gradient(135deg, #2f80ed, #12b886);
  box-shadow: 0 14px 28px rgba(47, 128, 237, 0.22);
}

.secondary-action {
  color: #175cd3;
  background: rgba(47, 128, 237, 0.10);
}

.hero-metrics {
  gap: 16px;
  margin-top: 44px;
}

.hero-metric {
  flex: 1;
  padding: 20px;
  border-radius: 24px;
  background: rgba(247, 250, 255, 0.86);
}

.metric-value {
  color: #101828;
  font-size: 30px;
  font-weight: 900;
}

.metric-label {
  margin-top: 6px;
  color: #667085;
  font-size: 14px;
}

.feature-board {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.feature-card {
  min-height: 220px;
  padding: 28px;
  border-radius: 30px;
}

.feature-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 18px;
  color: #175cd3;
  font-size: 24px;
  font-weight: 900;
  background: rgba(47, 128, 237, 0.10);
}

.feature-title {
  margin-top: 24px;
  color: #101828;
  font-size: 24px;
  font-weight: 900;
}

.feature-copy {
  margin-top: 10px;
  color: #667085;
  font-size: 15px;
  line-height: 1.65;
}

.feature-progress {
  height: 8px;
  margin-top: 24px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(47, 128, 237, 0.10);
}

.feature-progress__fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #2f80ed, #12b886);
}

.phone-stack {
  position: relative;
}

.phone-frame {
  position: absolute;
  width: 310px;
  height: 640px;
  padding: 14px;
  border-radius: 42px;
  background: #101828;
  box-shadow: 0 30px 90px rgba(16, 24, 40, 0.28);
}

.phone-frame--front {
  right: 56px;
  top: 78px;
  z-index: 2;
}

.phone-frame--back {
  right: 0;
  top: 220px;
  z-index: 1;
  transform: rotate(4deg) scale(0.94);
  opacity: 0.88;
}

.phone-screen {
  height: 100%;
  overflow: hidden;
  border-radius: 32px;
  background: linear-gradient(180deg, #f8fbff, #edf5ff);
  padding: 22px;
  box-sizing: border-box;
}

.mini-header {
  display: flex;
  justify-content: space-between;
  color: #101828;
  font-size: 18px;
  font-weight: 900;
}

.mini-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #12b886;
}

.mini-chat {
  margin-top: 22px;
  padding: 14px 16px;
  border-radius: 20px;
  color: #fff;
  font-size: 14px;
  line-height: 1.5;
  background: #2f80ed;
}

.mini-chat--ai {
  color: #344054;
  background: #fff;
}

.mini-workflow {
  margin-top: 24px;
  padding: 18px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.74);
}

.mini-step {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 0;
  color: #475467;
  font-size: 13px;
  font-weight: 700;
}

.mini-step__dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #12b886;
}

.phone-screen--camera {
  padding: 14px;
}

.camera-card {
  height: 430px;
  overflow: hidden;
  border-radius: 28px;
  background: #dbe7f7;
}

.camera-video,
.live-video,
.capture-preview video {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.mini-event {
  margin-top: 14px;
  padding: 14px;
  border-radius: 20px;
  background: #fff;
}

.mini-event text:first-child {
  display: block;
  color: #101828;
  font-size: 14px;
  font-weight: 900;
}

.mini-event text:last-child {
  display: block;
  margin-top: 5px;
  color: #667085;
  font-size: 12px;
}

.shot--dashboard,
.shot--command,
.shot--live,
.shot--events,
.shot--algorithm {
  display: grid;
  gap: 24px;
}

.shot--dashboard {
  grid-template-columns: 0.92fr 1.08fr;
}

.section-title-row {
  justify-content: space-between;
  margin-bottom: 18px;
}

.page-title {
  margin-top: 8px;
  color: #101828;
  font-size: 44px;
  line-height: 1.12;
  font-weight: 900;
  letter-spacing: -1.2px;
}

.live-chip,
.record-chip,
.read-button {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 40px;
  padding: 0 16px;
  border-radius: 999px;
  color: #067647;
  font-size: 14px;
  font-weight: 800;
  background: rgba(18, 184, 134, 0.10);
}

.robot-card {
  display: grid;
  grid-template-columns: 190px 1fr auto;
  gap: 24px;
  align-items: center;
  min-height: 250px;
  padding: 32px;
  border-radius: 34px;
}

.robot-orbit {
  position: relative;
  width: 164px;
  height: 164px;
}

.orbit-ring {
  position: absolute;
  inset: 0;
  border: 1px dashed rgba(47, 128, 237, 0.28);
  border-radius: 50%;
}

.orbit-ring--two {
  inset: 24px;
  border-color: rgba(18, 184, 134, 0.32);
}

.robot-core {
  position: absolute;
  inset: 52px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 28px;
  color: #fff;
  font-size: 34px;
  font-weight: 900;
  background: linear-gradient(135deg, #2f80ed, #12b886);
}

.robot-name {
  color: #101828;
  font-size: 30px;
  font-weight: 900;
}

.robot-desc {
  margin-top: 10px;
  max-width: 470px;
  color: #667085;
  font-size: 16px;
  line-height: 1.65;
}

.battery-row {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-top: 20px;
  color: #475467;
  font-weight: 800;
}

.battery-track {
  width: 210px;
  height: 10px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(18, 184, 134, 0.12);
}

.battery-fill {
  width: 86%;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #12b886, #56d364);
}

.robot-state {
  padding: 12px 18px;
  border-radius: 999px;
  color: #175cd3;
  font-weight: 900;
  background: rgba(47, 128, 237, 0.10);
}

.quick-grid,
.status-grid,
.control-grid {
  display: grid;
  gap: 18px;
}

.quick-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin-top: 24px;
}

.quick-card {
  min-height: 184px;
  padding: 26px;
  border-radius: 30px;
}

.quick-icon {
  font-size: 32px;
}

.quick-title {
  margin-top: 22px;
  color: #101828;
  font-size: 21px;
  font-weight: 900;
}

.quick-desc {
  margin-top: 8px;
  color: #667085;
  font-size: 14px;
  line-height: 1.55;
}

.dashboard-right {
  display: grid;
  grid-template-rows: 1fr 0.82fr;
  gap: 20px;
}

.chart-card {
  padding: 32px;
  border-radius: 34px;
}

.chart-head {
  justify-content: space-between;
}

.chart-label {
  color: #667085;
  font-size: 14px;
  font-weight: 800;
}

.chart-title {
  margin-top: 8px;
  color: #101828;
  font-size: 30px;
  font-weight: 900;
}

.chart-trend {
  padding: 10px 14px;
  border-radius: 999px;
  color: #067647;
  font-weight: 900;
  background: rgba(18, 184, 134, 0.12);
}

.line-chart {
  height: 270px;
  margin-top: 28px;
}

.line-chart svg {
  width: 100%;
  height: 100%;
}

.status-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.stat-card {
  padding: 26px;
  border-radius: 28px;
}

.stat-value {
  color: #101828;
  font-size: 34px;
  font-weight: 900;
}

.stat-label {
  margin-top: 8px;
  color: #344054;
  font-size: 16px;
  font-weight: 900;
}

.stat-hint {
  margin-top: 8px;
  color: #667085;
  font-size: 14px;
}

.shot--command {
  grid-template-columns: 0.92fr 1.08fr;
}

.command-panel,
.workflow-panel,
.live-main,
.event-center,
.algorithm-left,
.topology,
.sequence-card,
.capture-card {
  border-radius: 36px;
  padding: 36px;
}

.chat-list {
  margin-top: 42px;
}

.chat-row {
  display: flex;
  gap: 14px;
  margin-bottom: 18px;
}

.chat-row--user {
  flex-direction: row-reverse;
}

.avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex: 0 0 auto;
  border-radius: 16px;
  color: #fff;
  font-weight: 900;
  background: #2f80ed;
}

.avatar--bot {
  background: linear-gradient(135deg, #2f80ed, #12b886);
}

.bubble {
  max-width: 520px;
  padding: 18px 20px;
  border-radius: 24px;
  color: #fff;
  font-size: 19px;
  line-height: 1.6;
  background: #2f80ed;
}

.bubble--bot {
  color: #344054;
  background: rgba(255, 255, 255, 0.88);
}

.composer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-top: 46px;
  padding: 14px 14px 14px 24px;
  border-radius: 24px;
  color: #344054;
  font-size: 18px;
  font-weight: 800;
  background: rgba(255, 255, 255, 0.9);
}

.send-button {
  padding: 14px 22px;
  border-radius: 18px;
  color: #fff;
  background: linear-gradient(135deg, #2f80ed, #12b886);
}

.workflow-head {
  justify-content: space-between;
}

.panel-title {
  margin-top: 8px;
  color: #101828;
  font-size: 30px;
  font-weight: 900;
}

.progress-ring {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 84px;
  height: 84px;
  border-radius: 50%;
  color: #175cd3;
  font-size: 20px;
  font-weight: 900;
  background:
    radial-gradient(circle at center, #fff 55%, transparent 56%),
    conic-gradient(#2f80ed 0deg 260deg, rgba(47, 128, 237, 0.12) 260deg 360deg);
}

.workflow-list {
  margin-top: 34px;
}

.workflow-step {
  display: grid;
  grid-template-columns: 42px 1fr auto;
  gap: 16px;
  align-items: center;
  padding: 20px;
  margin-bottom: 14px;
  border: 1px solid rgba(47, 128, 237, 0.10);
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.66);
}

.workflow-step--active {
  border-color: rgba(47, 128, 237, 0.30);
  box-shadow: 0 18px 34px rgba(47, 128, 237, 0.12);
}

.step-marker {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 14px;
  color: #fff;
  font-weight: 900;
  background: #12b886;
}

.workflow-step--active .step-marker {
  background: #2f80ed;
}

.workflow-step--pending .step-marker {
  background: #d0d5dd;
}

.step-title {
  color: #101828;
  font-size: 18px;
  font-weight: 900;
}

.step-desc,
.step-time {
  margin-top: 4px;
  color: #667085;
  font-size: 14px;
}

.shot--live {
  grid-template-columns: 1.35fr 0.65fr;
}

.live-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.live-top {
  justify-content: space-between;
  margin-bottom: 24px;
}

.record-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #12b886;
}

.live-view {
  position: relative;
  flex: 1;
  min-height: 610px;
  overflow: hidden;
  border-radius: 34px;
  background: #d8e4ef;
}

.live-overlay {
  position: absolute;
  left: 24px;
  top: 24px;
  padding: 12px 16px;
  border-radius: 999px;
  color: #fff;
  font-weight: 900;
  background: rgba(16, 24, 40, 0.46);
  backdrop-filter: blur(12px);
}

.capture-button {
  position: absolute;
  left: 50%;
  bottom: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 74px;
  height: 74px;
  border: 4px solid rgba(255, 255, 255, 0.84);
  border-radius: 50%;
  transform: translateX(-50%);
  background: rgba(255, 255, 255, 0.22);
}

.capture-button view {
  width: 54px;
  height: 54px;
  border-radius: 50%;
  background: #fff;
}

.live-side {
  display: grid;
  grid-template-rows: 1fr auto;
  gap: 18px;
}

.capture-preview {
  height: 280px;
  margin-top: 22px;
  overflow: hidden;
  border-radius: 28px;
  background: #d8e4ef;
}

.capture-meta {
  margin-top: 22px;
}

.capture-meta view {
  display: flex;
  justify-content: space-between;
  padding: 14px 0;
  border-bottom: 1px solid rgba(102, 112, 133, 0.12);
  color: #667085;
  font-weight: 700;
}

.capture-meta text:last-child {
  color: #101828;
  font-weight: 900;
}

.control-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.control-button {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 88px;
  border-radius: 28px;
  color: #175cd3;
  font-size: 18px;
  font-weight: 900;
}

.shot--events {
  grid-template-columns: 1fr 360px;
  align-items: end;
}

.event-header {
  justify-content: space-between;
}

.filter-row {
  gap: 12px;
  margin-top: 26px;
}

.filter-chip {
  padding: 10px 16px;
  border-radius: 999px;
  color: #667085;
  font-weight: 800;
  background: rgba(102, 112, 133, 0.09);
}

.filter-chip.active {
  color: #175cd3;
  background: rgba(47, 128, 237, 0.12);
}

.filter-chip text {
  margin-left: 7px;
}

.event-list {
  margin-top: 26px;
}

.event-item {
  display: grid;
  grid-template-columns: 54px 1fr auto;
  gap: 18px;
  align-items: center;
  padding: 22px;
  margin-bottom: 16px;
  border: 1px solid rgba(102, 112, 133, 0.12);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.66);
}

.event-item.unread {
  border-color: rgba(47, 128, 237, 0.24);
  background: rgba(47, 128, 237, 0.06);
}

.event-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 50px;
  height: 50px;
  border-radius: 18px;
  color: #fff;
  font-weight: 900;
  background: linear-gradient(135deg, #2f80ed, #12b886);
}

.event-title-row {
  justify-content: space-between;
}

.event-title {
  color: #101828;
  font-size: 20px;
  font-weight: 900;
}

.event-time {
  color: #98a2b3;
  font-size: 13px;
}

.event-desc {
  margin-top: 8px;
  color: #667085;
  font-size: 15px;
}

.tag-row {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.tag {
  padding: 7px 10px;
  border-radius: 999px;
  color: #475467;
  font-size: 12px;
  font-weight: 800;
  background: rgba(102, 112, 133, 0.08);
}

.event-action {
  padding: 10px 14px;
  border-radius: 14px;
  color: #175cd3;
  font-weight: 900;
  background: rgba(47, 128, 237, 0.10);
}

.toast-card {
  display: flex;
  align-items: center;
  gap: 16px;
  align-self: end;
  margin-bottom: 26px;
  padding: 20px;
  border-radius: 26px;
  background: rgba(16, 24, 40, 0.88);
  box-shadow: 0 24px 70px rgba(16, 24, 40, 0.28);
}

.toast-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 16px;
  color: #fff;
  font-weight: 900;
  background: #12b886;
}

.toast-title {
  color: #fff;
  font-size: 17px;
  font-weight: 900;
}

.toast-copy {
  margin-top: 4px;
  color: rgba(255, 255, 255, 0.72);
  font-size: 13px;
}

.shot--algorithm {
  grid-template-columns: 0.82fr 1.18fr;
}

.pipeline {
  margin-top: 36px;
}

.pipeline-node {
  display: grid;
  grid-template-columns: 60px 1fr;
  gap: 18px;
  padding: 22px;
  margin-bottom: 16px;
  border-radius: 26px;
  background: rgba(255, 255, 255, 0.70);
}

.node-index {
  color: #2f80ed;
  font-size: 22px;
  font-weight: 900;
}

.pipeline-node--green .node-index {
  color: #12b886;
}

.pipeline-node--purple .node-index {
  color: #7c3aed;
}

.pipeline-node--orange .node-index {
  color: #f79009;
}

.node-title {
  color: #101828;
  font-size: 20px;
  font-weight: 900;
}

.node-desc {
  margin-top: 6px;
  color: #667085;
  font-size: 15px;
}

.algorithm-right {
  display: grid;
  grid-template-rows: 1.12fr 0.88fr;
  gap: 20px;
}

.topology {
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.topology-layer {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.topology-node,
.engine-node {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 92px;
  border-radius: 24px;
  color: #344054;
  font-size: 18px;
  font-weight: 900;
  background: rgba(255, 255, 255, 0.72);
}

.engine-node {
  min-height: 116px;
  color: #fff;
  background: linear-gradient(135deg, #2f80ed, #12b886);
  box-shadow: 0 20px 44px rgba(47, 128, 237, 0.22);
}

.topology-arrow {
  padding: 18px 0;
  color: #2f80ed;
  font-size: 30px;
  line-height: 1;
  text-align: center;
  font-weight: 900;
}

.sequence-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-top: 24px;
}

.sequence-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px;
  border-radius: 22px;
  color: #344054;
  font-weight: 800;
  background: rgba(255, 255, 255, 0.74);
}

.sequence-dot {
  width: 10px;
  height: 10px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: #12b886;
}
</style>
