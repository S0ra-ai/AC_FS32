<template>
  <view class="page">
    <DesktopSidebar />

    <view class="chat-shell">
      <view class="chat-header">
        <view>
          <text class="eyebrow">指令中心</text>
          <text class="page-title">告诉智巡你想让它做什么</text>
          <text class="page-subtitle">用一句话下达命令，智巡会自动安排路线和动作</text>
        </view>
        <view class="link-pill" :class="wsConnected ? 'link-pill--online' : 'link-pill--offline'">
          <view class="link-dot" />
          <text>{{ wsConnected ? '实时连接' : '本地待命' }}</text>
        </view>
      </view>

      <view class="workspace">
        <view class="conversation-card">
          <scroll-view
            scroll-y
            class="message-list"
            :scroll-into-view="scrollTarget"
            scroll-with-animation
          >
            <view
              v-for="(msg, idx) in messages"
              :id="'msg-' + idx"
              :key="idx"
              class="message-row"
              :class="`message-row--${msg.role}`"
            >
              <view class="message-avatar">
                <BaseIcon :name="msg.role === 'user' ? 'user' : 'device'" :size="18" aria-hidden />
              </view>
              <view class="message-bubble">
                <text class="message-role">{{ msg.role === 'user' ? '你' : '智巡助手' }}</text>
                <text class="message-text">{{ msg.content }}</text>
                <text v-if="msg._typing" class="typing">正在规划...</text>
              </view>
            </view>
          </scroll-view>

          <view class="quick-prompts">
            <view
              v-for="prompt in quickPrompts"
              :key="prompt"
              class="prompt-chip"
              @click="usePrompt(prompt)"
            >
              {{ prompt }}
            </view>
          </view>

          <view class="composer">
            <view class="input-wrap">
              <input
                v-model="inputText"
                class="chat-input"
                placeholder="例如：去客厅巡检一圈，遇到障碍就绕开"
                confirm-type="send"
                @confirm="sendText"
              />
            </view>
            <button class="send-button" type="button" @click="sendText">
              <BaseIcon name="send" :size="20" aria-hidden />
              <text>发送</text>
            </button>
          </view>
        </view>

        <view class="workflow-panel">
          <view class="panel-head">
            <view>
              <text class="panel-title">执行进度</text>
              <text class="panel-subtitle">任务编号 {{ workflow.taskId }}</text>
            </view>
            <view class="progress-ring">
              <text>{{ workflow.progress }}%</text>
            </view>
          </view>

          <view class="plan-card">
            <text class="plan-label">当前任务</text>
            <text class="plan-title">{{ workflow.title }}</text>
            <text class="plan-desc">{{ workflow.summary }}</text>
          </view>

          <view class="step-list">
            <view
              v-for="step in workflow.steps"
              :key="step.key"
              class="step-item"
              :class="`step-item--${step.status}`"
            >
              <view class="step-marker">
                <BaseIcon :name="stepIcon(step.status)" :size="15" aria-hidden />
              </view>
              <view class="step-main">
                <text class="step-title">{{ step.title }}</text>
                <text class="step-desc">{{ step.desc }}</text>
              </view>
              <text class="step-time">{{ step.time }}</text>
            </view>
          </view>

          <view class="telemetry-card">
            <view class="telemetry-row">
              <text>当前动作</text>
              <text>{{ workflow.dsl }}</text>
            </view>
            <view class="telemetry-row">
              <text>智巡反馈</text>
              <text>{{ workflow.observation }}</text>
            </view>
            <view class="telemetry-row">
              <text>安全守护</text>
              <text>{{ workflow.watcher }}</text>
            </view>
          </view>
        </view>
      </view>
    </view>

    <BottomTabBar />
  </view>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import DesktopSidebar from '@/components/desktop-sidebar/desktop-sidebar.vue'
import BottomTabBar from '@/components/BottomTabBar.vue'
import BaseIcon from '@/components/_base/Icon.vue'
import { conversationApi, createConversationWs } from '@/api/modules/conversation'
import { useAuthStore } from '@/store/auth'
import { WebSocketManager } from '@/utils/websocket'

interface Message {
  role: 'user' | 'ai'
  content: string
  _typing?: boolean
}

interface WorkflowStep {
  key: string
  title: string
  desc: string
  status: 'done' | 'active' | 'pending' | 'failed'
  time: string
}

const authStore = useAuthStore()
const inputText = ref('')
const scrollTarget = ref('')
const conversationId = ref<string | null>(null)
const wsConnected = ref(false)
const messages = ref<Message[]>([
  { role: 'user', content: '去客厅巡检一圈，避开沙发和桌椅' },
  { role: 'ai', content: '好的，已规划路线：玄关 → 客厅 → 餐厅，全程避开障碍。预计耗时 2 分 30 秒。' },
  { role: 'user', content: '看到人就停下来打个招呼' },
  { role: 'ai', content: '已添加问候动作。检测到人员后会停车 3 秒并播报“你好”。' },
])

let conversationWs: WebSocketManager | null = null

const quickPrompts = [
  '去客厅巡检一圈，避开障碍',
  '检查电量并回到起点',
  '开始建图，完成后保存地图',
]

const workflow = reactive({
  taskId: 'T-2604-018',
  planId: 'plan-local-001',
  title: '客厅日常巡检',
  summary: '沿玄关 → 客厅 → 餐厅路线，遇人停车问候，遇障自动绕开。',
  progress: 64,
  dsl: '前进 0.4 m/s · 右转 12°',
  observation: '已通过茶几，距沙发 1.2 米',
  watcher: '正常',
  steps: [
    { key: 'input', title: '收到指令', desc: '用户语音“客厅巡检一圈”', status: 'done', time: '15:42' },
    { key: 'plan', title: '生成路线', desc: '本地规划 3 个途经点', status: 'done', time: '15:42' },
    { key: 'validate', title: '安全检查', desc: '速度、转向、避障范围全部通过', status: 'done', time: '15:42' },
    { key: 'dispatch', title: '开始执行', desc: '小车进入客厅，速度 0.4 m/s', status: 'active', time: '15:43' },
    { key: 'observe', title: '实时反馈', desc: '已完成 2/3 段路线', status: 'pending', time: '—' },
  ] as WorkflowStep[],
})

function ensureWs(): WebSocketManager | null {
  if (conversationWs?.isConnected) return conversationWs

  const token = uni.getStorageSync('token')
  if (!token) return null

  conversationWs = createConversationWs('default', token, {
    onConnect: () => {
      wsConnected.value = true
      conversationWs?.send({ type: 'subscribe_actions' })
    },
    onClose: () => {
      wsConnected.value = false
    },
    onMessage: handleWsMessage,
  })
  conversationWs.connect()
  return conversationWs
}

function handleWsMessage(msg: any): void {
  switch (msg.type) {
    case 'thinking':
      messages.value.push({ role: 'ai', content: '', _typing: true })
      setWorkflowRunning('正在生成计划', 'Planner 已开始解析用户意图')
      scrollToBottom()
      break
    case 'chunk': {
      const last = messages.value[messages.value.length - 1]
      if (last && last.role === 'ai' && last._typing) {
        last.content += msg.content || ''
        scrollToBottom()
      }
      break
    }
    case 'reply':
      finishAssistantReply(msg.reply || '已生成执行计划。')
      if (msg.conversation_id) conversationId.value = msg.conversation_id
      break
    case 'action_result':
      workflow.observation = msg.message || msg.status || '收到动作回传'
      workflow.steps[4].status = msg.status === 'failed' ? 'failed' : 'done'
      workflow.steps[4].time = 'now'
      workflow.progress = msg.status === 'failed' ? 72 : 100
      break
    case 'error':
      finishAssistantReply('抱歉，请求失败：' + (msg.error || '未知错误'), true)
      break
  }
}

onMounted(async () => {
  authStore.initFromStorage()
  await loadHistory()
  ensureWs()
})

onUnmounted(() => {
  conversationWs?.close()
  conversationWs = null
})

async function loadHistory(): Promise<void> {
  try {
    const listRes = await conversationApi.listConversations(1) as any
    const data = listRes?.data || listRes
    if (data?.conversations?.length > 0) {
      const lastConv = data.conversations[0]
      conversationId.value = lastConv.conversation_id
      const histRes = await conversationApi.getHistory(lastConv.conversation_id, 1, 20) as any
      const histData = histRes?.data || histRes
      if (histData?.messages?.length > 0) {
        messages.value = histData.messages.map((m: any) => ({
          role: m.role === 'assistant' ? 'ai' : 'user',
          content: m.content,
        }))
        scrollToBottom()
        return
      }
    }
  } catch (error) {
    console.warn('[Conversation] history unavailable, use local welcome state', error)
  }

  messages.value = [
    {
      role: 'ai',
      content: '你好，我是智巡助手。你可以用自然语言描述任务，我会把它转换成可校验的机器人动作计划。',
    },
  ]
}

function usePrompt(prompt: string): void {
  inputText.value = prompt
}

function scrollToBottom(): void {
  nextTick(() => {
    scrollTarget.value = 'msg-' + (messages.value.length - 1)
  })
}

async function sendText(): Promise<void> {
  const text = inputText.value.trim()
  if (!text) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  setWorkflowRunning('正在规划任务', 'Planner 正在抽取动作 DSL 与约束条件')
  scrollToBottom()

  const ws = ensureWs()
  if (ws) {
    ws.send({
      type: 'message',
      content: text,
      conversation_id: conversationId.value || undefined,
    })
    return
  }

  try {
    const res = await conversationApi.chat({
      message: text,
      conversation_id: conversationId.value || undefined,
    }) as any
    const data = res?.data || res
    if (data.conversation_id) conversationId.value = data.conversation_id
    finishAssistantReply(data.reply || '已生成执行计划。')
  } catch (error) {
    console.warn('[Conversation] chat fallback failed, use local demo workflow', error)
    finishAssistantReply('已生成本地演示计划：先检查电量与避障状态，再下发巡检动作，等待车端观测回传。')
  }
}

function setWorkflowRunning(title: string, summary: string): void {
  workflow.taskId = `task-${Date.now().toString().slice(-6)}`
  workflow.planId = `plan-${Math.random().toString(16).slice(2, 8)}`
  workflow.title = title
  workflow.summary = summary
  workflow.progress = 46
  workflow.dsl = 'move.goto + perceive.scan'
  workflow.observation = '等待首条回传'
  workflow.watcher = '监听低电量/障碍/定位质量'
  workflow.steps = [
    { key: 'input', title: '输入接收', desc: '文本指令已进入任务队列', status: 'done', time: '0 ms' },
    { key: 'plan', title: '计划生成', desc: '生成候选计划和动作序列', status: 'active', time: '进行中' },
    { key: 'validate', title: '约束校验', desc: '检查 op、参数范围和风险等级', status: 'pending', time: '-' },
    { key: 'dispatch', title: '动作下发', desc: '等待 MQTT 通道或本地执行器', status: 'pending', time: '-' },
    { key: 'observe', title: '观测回传', desc: '等待 ActionResult 与 Watcher', status: 'pending', time: '-' },
  ]
}

function finishAssistantReply(reply: string, failed = false): void {
  const last = messages.value[messages.value.length - 1]
  if (last && last.role === 'ai' && last._typing) {
    last.content = reply
    last._typing = false
  } else {
    messages.value.push({ role: 'ai', content: reply })
  }
  workflow.title = failed ? '计划生成失败' : '巡检计划已生成'
  workflow.summary = failed ? '请求失败，请检查网络或登录状态。' : '计划已通过本地校验，等待端侧连接后下发。'
  workflow.progress = failed ? 54 : 86
  workflow.dsl = failed ? 'n/a' : 'move.goto(room=living_room) -> perceive.scan -> move.return'
  workflow.observation = failed ? '无回传' : '首动作待下发'
  workflow.steps = [
    { key: 'input', title: '输入接收', desc: '用户指令已记录', status: 'done', time: '0 ms' },
    { key: 'plan', title: '计划生成', desc: failed ? 'Planner 返回错误' : '生成 3 步动作计划', status: failed ? 'failed' : 'done', time: '320 ms' },
    { key: 'validate', title: '约束校验', desc: failed ? '未进入校验' : 'op 与参数范围通过校验', status: failed ? 'pending' : 'done', time: '42 ms' },
    { key: 'dispatch', title: '动作下发', desc: failed ? '未下发' : '等待 MQTT/端侧执行器连接', status: failed ? 'pending' : 'active', time: '待连接' },
    { key: 'observe', title: '观测回传', desc: '等待车端 ActionResult', status: 'pending', time: '-' },
  ]
  scrollToBottom()
}

function stepIcon(status: WorkflowStep['status']): string {
  if (status === 'done') return 'check'
  if (status === 'failed') return 'x'
  if (status === 'active') return 'activity'
  return 'chevron'
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  overflow-x: hidden;
  background: var(--bg-secondary, #f2f2f7);
}

.chat-shell {
  min-height: 100vh;
  width: 100%;
  box-sizing: border-box;
  padding: 24px 24px 112px;
  overflow-x: hidden;
}

.chat-header,
.workspace,
.panel-head,
.telemetry-row,
.composer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.chat-header,
.workspace {
  max-width: 1180px;
  margin: 0 auto;
}

.chat-header {
  margin-bottom: 18px;
}

.eyebrow,
.page-subtitle,
.panel-subtitle,
.plan-label,
.plan-desc,
.step-desc,
.step-time,
.telemetry-row text:first-child,
.message-role,
.typing {
  color: var(--text-secondary, rgba(60, 60, 67, 0.6));
  font-size: 12px;
  line-height: 16px;
}

.eyebrow {
  display: block;
  margin-bottom: 6px;
  color: var(--brand-primary, #007aff);
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.page-title {
  display: block;
  color: var(--text-primary, #1d1d1f);
  font-size: 34px;
  line-height: 41px;
  font-weight: 800;
}

.page-subtitle {
  display: block;
  margin-top: 6px;
  font-size: 15px;
}

.link-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 999px;
  color: #8a5a00;
  background: rgba(255, 204, 0, 0.18);
  font-size: 13px;
  font-weight: 800;
}

.link-pill--online {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.link-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.workspace {
  align-items: stretch;
}

.conversation-card,
.workflow-panel {
  box-sizing: border-box;
  border: 1px solid rgba(60, 60, 67, 0.08);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 20px 50px rgba(15, 23, 42, 0.08);
}

.conversation-card {
  display: flex;
  flex: 1.1;
  min-width: 0;
  min-height: 560px;
  height: calc(100vh - 150px);
  flex-direction: column;
  overflow: hidden;
}

.workflow-panel {
  flex: 0.9;
  min-width: 360px;
  padding: 22px;
}

.message-list {
  flex: 1;
  min-height: 0;
  padding: 22px;
}

.message-row {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;
}

.message-row--user {
  flex-direction: row-reverse;
}

.message-avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  border-radius: 50%;
  color: #007aff;
  background: rgba(0, 122, 255, 0.12);
}

.message-row--user .message-avatar {
  color: #34c759;
  background: rgba(52, 199, 89, 0.14);
}

.message-bubble {
  max-width: min(78%, 520px);
  padding: 14px 16px;
  border-radius: 20px;
  color: var(--text-primary, #1d1d1f);
  background: var(--bg-secondary, #f2f2f7);
}

.message-row--user .message-bubble {
  color: #fff;
  background: linear-gradient(135deg, #007aff, #5ac8fa);
}

.message-row--user .message-role {
  color: rgba(255, 255, 255, 0.76);
}

.message-role,
.message-text,
.typing {
  display: block;
}

.message-text {
  margin-top: 4px;
  font-size: 15px;
  line-height: 22px;
}

.quick-prompts {
  display: flex;
  gap: 10px;
  padding: 0 22px 14px;
  overflow-x: auto;
}

.prompt-chip {
  flex: 0 0 auto;
  padding: 8px 12px;
  border-radius: 999px;
  color: var(--brand-primary, #007aff);
  background: rgba(0, 122, 255, 0.1);
  font-size: 13px;
  font-weight: 700;
}

.composer {
  padding: 16px;
  border-top: 1px solid rgba(60, 60, 67, 0.1);
  background: rgba(255, 255, 255, 0.86);
}

.input-wrap {
  flex: 1;
  min-width: 0;
}

.chat-input {
  width: 100%;
  height: 44px;
  box-sizing: border-box;
  padding: 0 16px;
  border: 0;
  border-radius: 18px;
  color: var(--text-primary, #1d1d1f);
  background: var(--bg-secondary, #f2f2f7);
  font-size: 15px;
}

.send-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 44px;
  padding: 0 16px;
  border: 0;
  border-radius: 18px;
  color: #fff;
  background: #007aff;
  font-size: 15px;
  font-weight: 800;
}

.send-button::after {
  border: 0;
}

.panel-title,
.plan-title,
.step-title,
.progress-ring text,
.telemetry-row text:last-child {
  color: var(--text-primary, #1d1d1f);
  font-weight: 800;
}

.panel-title {
  display: block;
  font-size: 22px;
  line-height: 28px;
}

.progress-ring {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 58px;
  height: 58px;
  border-radius: 50%;
  background: conic-gradient(#007aff 0 86%, rgba(120, 120, 128, 0.16) 86% 100%);
}

.progress-ring text {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: #fff;
  font-size: 13px;
}

.plan-card,
.telemetry-card {
  margin-top: 18px;
  padding: 16px;
  border-radius: 22px;
  background: var(--bg-secondary, #f2f2f7);
}

.plan-title {
  display: block;
  margin: 7px 0 5px;
  font-size: 20px;
}

.step-list {
  margin-top: 18px;
}

.step-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 13px 0;
  border-bottom: 1px solid rgba(60, 60, 67, 0.1);
}

.step-item:last-child {
  border-bottom: 0;
}

.step-marker {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  color: rgba(60, 60, 67, 0.5);
  background: rgba(120, 120, 128, 0.14);
}

.step-item--done .step-marker {
  color: #16743a;
  background: rgba(52, 199, 89, 0.14);
}

.step-item--active .step-marker {
  color: #005ecb;
  background: rgba(0, 122, 255, 0.14);
}

.step-item--failed .step-marker {
  color: #b42318;
  background: rgba(255, 59, 48, 0.14);
}

.step-main {
  flex: 1;
  min-width: 0;
}

.step-title {
  display: block;
  font-size: 15px;
}

.telemetry-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.telemetry-row {
  align-items: flex-start;
}

.telemetry-row text:last-child {
  max-width: 68%;
  text-align: right;
  font-size: 13px;
}

@media (min-width: 768px) {
  .chat-shell {
    width: calc(100vw - 200px);
    padding-bottom: 32px;
  }
}

@media (min-width: 768px) and (max-width: 1180px) {
  .chat-header,
  .workspace {
    align-items: stretch;
    flex-direction: column;
  }

  .workflow-panel {
    min-width: 0;
  }
}

@media (max-width: 980px) {
  .chat-header,
  .workspace {
    align-items: stretch;
    flex-direction: column;
  }

  .workflow-panel {
    min-width: 0;
  }

  .conversation-card {
    height: auto;
    min-height: 560px;
  }
}
</style>
