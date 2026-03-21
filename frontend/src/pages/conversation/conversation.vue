<template>
  <view class="page">
    <desktop-sidebar />
    <tm-navbar title="AI 对话" :showNavBack="false" />

    <view class="toolbar">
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
            </tm-sheet>
          </view>
          <!-- 动作卡片 -->
          <view class="action-cards" v-if="msg.actions && msg.actions.length">
            <tm-button
              v-for="(action, aIdx) in msg.actions"
              :key="aIdx"
              size="s"
              skin="outlined"
              @click="executeAction(action)"
            >{{ action.label || action.type }}</tm-button>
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
  </view>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { conversationApi } from '@/api/modules/conversation'
import { deviceApi } from '@/api/modules/device'

const statusBarHeight = getStatusBarHeight()
const inputText = ref('')
const isRecording = ref(false)
const scrollTarget = ref('')

const HISTORY_KEY = 'chat_history'
const MAX_HISTORY = 100

interface Message {
  role: 'user' | 'ai'
  content: string
  actions?: any[]
}

const messages = ref<Message[]>([])

let recorder: UniApp.RecorderManager | null = null

onMounted(() => {
  loadHistory()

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
})

function saveHistory() {
  const toSave = messages.value.slice(-MAX_HISTORY).map(m => ({
    role: m.role,
    content: m.content
  }))
  try {
    uni.setStorageSync(HISTORY_KEY, JSON.stringify(toSave))
  } catch (_) {}
}

function loadHistory() {
  try {
    const saved = uni.getStorageSync(HISTORY_KEY)
    if (saved) {
      const parsed = typeof saved === 'string' ? JSON.parse(saved) : saved
      if (Array.isArray(parsed) && parsed.length > 0) {
        messages.value = parsed
        scrollToBottom()
        return
      }
    }
  } catch (_) {}
  messages.value = [
    { role: 'ai', content: '你好！我是 AC_FS32 智能助手，有什么可以帮你的？' }
  ]
}

function clearHistory() {
  uni.showModal({
    title: '清空对话',
    content: '确定要清空所有对话记录吗？',
    success: (res) => {
      if (res.confirm) {
        messages.value = [
          { role: 'ai', content: '你好！我是 AC_FS32 智能助手，有什么可以帮你的？' }
        ]
        saveHistory()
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

  try {
    const res = await conversationApi.chat({ message: text })
    messages.value.push({
      role: 'ai',
      content: res.reply,
      actions: res.actions,
    })
  } catch (e: any) {
    messages.value.push({ role: 'ai', content: '抱歉，请求失败：' + (e.message || '网络错误') })
  }
  saveHistory()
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
      messages.value.push({ role: 'ai', content: res.reply, actions: res.actions })
    }
  } catch (e: any) {
    messages.value.push({ role: 'ai', content: '语音识别失败' })
  }
  saveHistory()
  scrollToBottom()
}

async function executeAction(action: any) {
  try {
    switch (action.type) {
      case 'device_control': {
        const deviceId = action.device_id || 'default'
        await deviceApi.sendCommand(deviceId, {
          action: action.action || action.command,
          params: action.params || {}
        })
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
        const res = await conversationApi.chat({ message: action.command || action.label })
        messages.value.push({ role: 'ai', content: res.reply, actions: res.actions })
        scrollToBottom()
        break
      }

      default:
        uni.showToast({ title: `未知操作: ${action.type}`, icon: 'none' })
    }
  } catch (e: any) {
    uni.showToast({ title: '操作失败: ' + (e.message || '未知错误'), icon: 'none' })
  }
}
</script>

<style scoped>
.page { display: flex; flex-direction: column; height: 100vh; background: #f5f5f5; }
.toolbar {
  display: flex;
  justify-content: flex-end;
  padding: 8rpx 24rpx;
  background: #ffffff;
}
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
.action-cards { display: flex; flex-wrap: wrap; gap: 12rpx; margin-top: 12rpx; }
.input-area {
  background: #ffffff; padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  border-top: 1rpx solid #eeeeee;
}
.input-row { display: flex; align-items: center; gap: 16rpx; }
.input-wrap { flex: 1; }

@media screen and (min-width: 768px) {
  .page {
    max-width: 720px;
    margin: 0 auto;
  }
}
</style>
