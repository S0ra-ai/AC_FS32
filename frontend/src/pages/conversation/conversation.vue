<template>
  <view class="page">
    <desktop-sidebar />
    <tm-navbar title="Chat" :showNavBack="false" />

    <view class="toolbar">
      <view class="ws-status" :class="wsConnected ? 'connected' : 'disconnected'">
        <text class="ws-dot">{{ wsConnected ? '●' : '○' }}</text>
        <text class="ws-label">{{ wsConnected ? '实时' : '离线' }}</text>
      </view>
      <text class="clear-btn" @click="clearHistory">清空记录</text>
    </view>

    <!-- 消息列表 -->
    <scroll-view
      scroll-y
      class="message-list"
      :scroll-into-view="scrollTarget"
      scroll-with-animation
    >
      <view class="message-wrap" v-for="(msg, idx) in messages" :key="idx" :id="'msg-' + idx">
        <!-- 用户消息 -->
        <view class="message user" v-if="msg.role === 'user'">
          <view class="bubble-wrap">
            <tm-sheet color="primary" :round="16" :padding="[20,28,20,28]" :margin="[0,0,0,0]">
              <text class="text-white">{{ msg.content }}</text>
            </tm-sheet>
          </view>
        </view>
        <!-- AI 回复 -->
        <view class="message ai" v-else>
          <view class="bubble-wrap">
            <tm-sheet color="white" :round="16" :padding="[20,28,20,28]" :margin="[0,0,0,0]" :shadow="2">
              <text class="text-dark">{{ msg.content }}</text>
              <!-- Typing indicator -->
              <text v-if="msg._typing" class="typing-indicator">正在思考...</text>
            </tm-sheet>
          </view>
          <!-- 动作卡片 -->
          <view class="action-cards" v-if="msg.actions && msg.actions.length">
            <view
              v-for="(action, aIdx) in msg.actions"
              :key="aIdx"
              class="action-card"
              :class="'status-' + actionStatus(action)"
            >
              <text class="action-title">{{ actionTitle(action) }}</text>
              <text class="action-status">{{ actionStatusText(action) }}</text>
              <text v-if="action.command_id" class="action-id">ID: {{ action.command_id }}</text>
              <text v-if="action.result_message" class="action-message">{{ action.result_message }}</text>
              <tm-button
                v-if="isExecutableAction(action)"
                size="s"
                skin="outlined"
                @click="executeAction(action)"
              >执行</tm-button>
            </view>
          </view>
        </view>
      </view>
      <view style="height: 20rpx;" />
    </scroll-view>

    <!-- 输入区域 -->
    <view class="input-area">
      <view class="input-row">
        <tm-button
          icon="mic-2-line"
          :bgColor="isRecording ? 'red' : 'primary'"
          :round="24"
          size="s"
          :width="88"
          :height="88"
          @touchstart="startRecord"
          @touchend="stopRecord"
        >{{ isRecording ? '松开' : '' }}</tm-button>
        <view class="input-wrap">
          <tm-input
            v-model="inputText"
            placeholder="输入消息..."
            confirmType="send"
            @confirm="sendText"
          />
        </view>
        <tm-button
          v-if="inputText.trim()"
          icon="send-plane-fill"
          :round="24"
          size="s"
          :width="88"
          :height="88"
          @click="sendText"
        ></tm-button>
      </view>
    </view>
    <bottom-tab-bar />
  </view>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { conversationApi, createConversationWs } from '@/api/modules/conversation'
import { deviceApi } from '@/api/modules/device'
import { useAuthStore } from '@/store/auth'
import { WebSocketManager } from '@/utils/websocket'

const statusBarHeight = getStatusBarHeight()
const authStore = useAuthStore()
const inputText = ref('')
const isRecording = ref(false)
const scrollTarget = ref('')
const conversationId = ref<string | null>(null)
const wsConnected = ref(false)

interface Message {
  role: 'user' | 'ai'
  content: string
  actions?: any[]
  _typing?: boolean
}

const messages = ref<Message[]>([])

let recorder: UniApp.RecorderManager | null = null
let conversationWs: WebSocketManager | null = null

/** 建立或重建对话 WS 连接 */
function ensureWs(): WebSocketManager | null {
  if (conversationWs?.isConnected) return conversationWs

  const token = uni.getStorageSync('token')
  if (!token) return null

  conversationWs = createConversationWs('default', token, {
    onConnect: () => {
      wsConnected.value = true
      // 订阅 action 结果推送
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

/** 处理 WS 推送消息 */
function handleWsMessage(msg: any) {
  switch (msg.type) {
    case 'thinking': {
      // 追加一个 typing 占位消息
      messages.value.push({ role: 'ai', content: '', _typing: true })
      scrollToBottom()
      break
    }
    case 'chunk': {
      // 将 chunk 追加到当前 typing 消息
      const last = messages.value[messages.value.length - 1]
      if (last && last.role === 'ai' && last._typing) {
        last.content += msg.content || ''
        scrollToBottom()
      }
      break
    }
    case 'chunk_replace': {
      // 替换当前 typing 消息的全部内容
      const last = messages.value[messages.value.length - 1]
      if (last && last.role === 'ai' && last._typing) {
        last.content = msg.content || ''
        scrollToBottom()
      }
      break
    }
    case 'reply': {
      // 完成：移除 typing 标记，填充动作
      const last = messages.value[messages.value.length - 1]
      if (last && last.role === 'ai' && last._typing) {
        last.content = msg.reply || last.content
        last.actions = msg.actions || []
        last._typing = false
      }
      if (msg.conversation_id) {
        conversationId.value = msg.conversation_id
      }
      scrollToBottom()
      break
    }
    case 'action_result': {
      // 更新已有 action 卡片状态
      if (msg.command_id) {
        for (const m of messages.value) {
          if (!m.actions) continue
          for (const a of m.actions) {
            if (a.command_id === msg.command_id) {
              a.status = msg.status
              a.result_message = msg.message
            }
          }
        }
      }
      break
    }
    case 'error': {
      const last = messages.value[messages.value.length - 1]
      if (last && last.role === 'ai' && last._typing) {
        last.content = '抱歉，请求失败：' + (msg.error || '未知错误')
        last._typing = false
      } else {
        messages.value.push({ role: 'ai', content: '抱歉，请求失败：' + (msg.error || '未知错误') })
      }
      scrollToBottom()
      break
    }
    case 'pong':
    case 'subscribed':
      // 忽略
      break
  }
}

onMounted(async () => {
  await loadHistory()
  ensureWs()

  // #ifndef H5
  try {
    recorder = uni.getRecorderManager()
    recorder.onStop((res: any) => {
      isRecording.value = false
      if (res.tempFilePath) {
        handleVoiceInput(res.tempFilePath)
      }
    })
  } catch (e) {
    console.warn('[Conversation] RecorderManager not available')
  }
  // #endif
})

onUnmounted(() => {
  recorder = null
  conversationWs?.close()
  conversationWs = null
})

async function loadHistory() {
  try {
    // 从 API 加载最近的会话
    const listRes = await conversationApi.listConversations(1) as any
    const data = listRes?.data || listRes
    if (data?.conversations?.length > 0) {
      const lastConv = data.conversations[0]
      conversationId.value = lastConv.conversation_id

      // 加载该会话的历史消息
      const histRes = await conversationApi.getHistory(
        lastConv.conversation_id, 1, 100
      ) as any
      const histData = histRes?.data || histRes
      if (histData?.messages?.length > 0) {
        messages.value = histData.messages.map((m: any) => ({
          role: m.role === 'assistant' ? 'ai' : m.role,
          content: m.content,
        }))
        scrollToBottom()
        return
      }
    }
  } catch (e) {
    console.warn('[Conversation] API 加载失败，使用默认欢迎消息')
  }

  // 回退：默认欢迎消息
  messages.value = [
    { role: 'ai', content: '你好！我是 AC_FS32 智能助手，有什么可以帮你的？' }
  ]
}

function clearHistory() {
  uni.showModal({
    title: '清空对话',
    content: '确定要清空所有对话记录吗？',
    success: async (res) => {
      if (res.confirm) {
        // 删除 DB 中的会话
        const userId = authStore.user?.id
        if (conversationId.value) {
          try {
            await conversationApi.deleteConversation(conversationId.value)
          } catch (_) {}
        }
        conversationId.value = null
        messages.value = [
          { role: 'ai', content: '你好！我是 AC_FS32 智能助手，有什么可以帮你的？' }
        ]
        uni.showToast({ title: '已清空', icon: 'success' })
      }
    }
  })
}

function scrollToBottom() {
  nextTick(() => {
    scrollTarget.value = 'msg-' + (messages.value.length - 1)
  })
}

async function sendText() {
  const text = inputText.value.trim()
  if (!text) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  scrollToBottom()

  // 优先走 WS 实时通道
  const ws = ensureWs()
  if (ws) {
    ws.send({
      type: 'message',
      content: text,
      conversation_id: conversationId.value || undefined,
    })
    return
  }

  // WS 不可用时回退到 REST
  try {
    const res = await conversationApi.chat({
      message: text,
      conversation_id: conversationId.value || undefined,
    }) as any
    const data = res?.data || res
    if (data.conversation_id) {
      conversationId.value = data.conversation_id
    }
    messages.value.push({
      role: 'ai',
      content: data.reply,
      actions: data.actions,
    })
  } catch (e: any) {
    messages.value.push({ role: 'ai', content: '抱歉，请求失败：' + (e.message || '网络错误') })
  }
  scrollToBottom()
}

function startRecord() {
  isRecording.value = true
  recorder?.start({ format: 'mp3', sampleRate: 16000, numberOfChannels: 1 })
}

function stopRecord() {
  recorder?.stop()
}

async function handleVoiceInput(filePath: string) {
  messages.value.push({ role: 'user', content: '🎤 语音消息...' })
  scrollToBottom()

  try {
    const res: any = await conversationApi.uploadVoice(filePath)
    messages.value[messages.value.length - 1].content = res.text || '🎤 (语音)'
    if (res.reply) {
      if (res.conversation_id) {
        conversationId.value = res.conversation_id
      }
      messages.value.push({ role: 'ai', content: res.reply, actions: res.actions })
    }
  } catch (e: any) {
    messages.value.push({ role: 'ai', content: '语音识别失败' })
  }
  scrollToBottom()
}

async function executeAction(action: any) {
  if (action.status) {
    uni.showToast({ title: actionStatusText(action), icon: 'none' })
    return
  }

  try {
    switch (action.type) {
      case 'device_control': {
        const deviceId = action.device_id || 'default'
        await deviceApi.sendAction(deviceId, action.action || action.command, action.params || {})
        uni.showToast({ title: '指令已发送', icon: 'success' })
        break
      }

      case 'navigate': {
        const url = action.url || action.page
        if (url) {
          if (url.includes('/pages/index/') || url.includes('/pages/devices/') ||
              url.includes('/pages/conversation/') || url.includes('/pages/fitness/') ||
              url.includes('/pages/settings/')) {
            uni.switchTab({ url })
          } else {
            uni.navigateTo({ url })
          }
        }
        break
      }

      case 'command': {
        // 通过 WS 发送命令（回退 REST）
        const ws = ensureWs()
        if (ws) {
          ws.send({
            type: 'message',
            content: action.command || action.label,
            conversation_id: conversationId.value || undefined,
          })
        } else {
          const cmdRes = await conversationApi.chat({
            message: action.command || action.label,
            conversation_id: conversationId.value || undefined,
          }) as any
          const cmdData = cmdRes?.data || cmdRes
          if (cmdData.conversation_id) {
            conversationId.value = cmdData.conversation_id
          }
          messages.value.push({ role: 'ai', content: cmdData.reply, actions: cmdData.actions })
          scrollToBottom()
        }
        break
      }

      default:
        uni.showToast({ title: `未知操作: ${action.type}`, icon: 'none' })
    }
  } catch (e: any) {
    uni.showToast({ title: '操作失败: ' + (e.message || '未知错误'), icon: 'none' })
  }
}

function actionTitle(action: any) {
  return action.label || action.name || action.action || action.command || action.type || '动作'
}

function actionStatus(action: any) {
  return action.status || (action.type ? 'pending' : 'accepted')
}

function actionStatusText(action: any) {
  const status = actionStatus(action)
  const textMap: Record<string, string> = {
    accepted: '指令通道已受理，等待小车回传结果',
    rejected: '指令已拒绝',
    failed: '指令发送失败',
    succeeded: '执行成功',
    running: '执行中',
    timeout: '执行超时',
    aborted: '已中止',
    pending: '待确认执行',
  }
  return textMap[status] || status
}

function isExecutableAction(action: any) {
  return !action.status && action.type !== 'command'
}
</script>

<style scoped>
.page { display: flex; flex-direction: column; height: 100vh; background: #f5f5f5; }
.toolbar {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16rpx;
  padding: 8rpx 24rpx;
  background: #ffffff;
}
.ws-status {
  display: flex;
  align-items: center;
  gap: 4rpx;
  font-size: 22rpx;
}
.ws-status.connected { color: #31c48d; }
.ws-status.disconnected { color: #999999; }
.ws-dot { font-size: 18rpx; }
.ws-label { font-size: 22rpx; }
.clear-btn {
  font-size: 24rpx;
  color: #999999;
}
.message-list { flex: 1; padding: 24rpx; }
.message-wrap { margin-bottom: 24rpx; }
.message { display: flex; flex-direction: column; }
.message.user { align-items: flex-end; }
.message.ai { align-items: flex-start; }
.bubble-wrap { max-width: 75%; }
.text-white { color: #ffffff; font-size: 28rpx; line-height: 1.5; }
.text-dark { color: #333333; font-size: 28rpx; line-height: 1.5; }
.typing-indicator {
  color: #999999;
  font-size: 26rpx;
  font-style: italic;
}
.action-cards { display: flex; flex-direction: column; gap: 12rpx; margin-top: 12rpx; }
.action-card {
  display: flex;
  flex-direction: column;
  gap: 6rpx;
  padding: 16rpx;
  border-radius: 12rpx;
  background: #ffffff;
  border: 1rpx solid #e5e5e5;
}
.action-title { font-size: 26rpx; color: #222222; font-weight: 600; }
.action-status { font-size: 24rpx; color: #666666; }
.action-id,
.action-message { font-size: 22rpx; color: #888888; }
.status-accepted { border-color: #4c9ffe; background: #f3f8ff; }
.status-rejected,
.status-failed,
.status-timeout,
.status-aborted { border-color: #ff6b6b; background: #fff5f5; }
.status-succeeded { border-color: #31c48d; background: #f0fff8; }
.input-area {
  background: #ffffff; padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  margin-bottom: calc(62px + env(safe-area-inset-bottom));
  border-top: 1rpx solid #eeeeee;
}
.input-row { display: flex; align-items: center; gap: 16rpx; }
.input-wrap { flex: 1; }

@media screen and (min-width: 768px) {
  .input-area {
    margin-bottom: 0;
  }

  .page {
    max-width: 720px;
    margin: 0 auto;
  }
}
</style>
