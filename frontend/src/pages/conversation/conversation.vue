<template>
  <view class="page">
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <text class="page-title">AI 对话</text>
      </view>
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
          <view class="bubble user-bubble">
            <text class="bubble-text">{{ msg.content }}</text>
          </view>
        </view>
        <!-- AI 回复 -->
        <view class="message ai" v-else>
          <view class="bubble ai-bubble">
            <text class="bubble-text">{{ msg.content }}</text>
          </view>
          <!-- 动作卡片 -->
          <view class="action-cards" v-if="msg.actions && msg.actions.length">
            <view class="action-card" v-for="(action, aIdx) in msg.actions" :key="aIdx"
              @click="executeAction(action)">
              <text class="action-card-text">{{ action.label || action.type }}</text>
            </view>
          </view>
        </view>
      </view>
      <view style="height: 20rpx;" />
    </scroll-view>

    <!-- 输入区域 -->
    <view class="input-area">
      <view class="input-row">
        <view class="voice-btn" @touchstart="startRecord" @touchend="stopRecord"
          :class="{ recording: isRecording }">
          <text class="voice-icon">🎤</text>
        </view>
        <input
          class="chat-input"
          v-model="inputText"
          placeholder="输入消息..."
          confirm-type="send"
          @confirm="sendText"
        />
        <view class="send-btn" @click="sendText" v-if="inputText.trim()">
          <text class="send-icon">➤</text>
        </view>
      </view>
    </view>
  </view>
</template>

<script setup lang="ts">
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { conversationApi } from '@/api/modules/conversation'

const statusBarHeight = getStatusBarHeight()
const inputText = ref('')
const isRecording = ref(false)
const scrollTarget = ref('')

interface Message {
  role: 'user' | 'ai'
  content: string
  actions?: any[]
}

const messages = ref<Message[]>([
  { role: 'ai', content: '你好！我是 AC_FS32 智能助手，有什么可以帮你的？' },
])

let recorder: UniApp.RecorderManager | null = null

onMounted(() => {
  recorder = uni.getRecorderManager()
  recorder.onStop((res: any) => {
    isRecording.value = false
    if (res.tempFilePath) {
      handleVoiceInput(res.tempFilePath)
    }
  })
})

onUnmounted(() => {
  recorder = null
})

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
    // 更新为识别结果
    messages.value[messages.value.length - 1].content = res.text || '🎤 (语音)'
    if (res.reply) {
      messages.value.push({ role: 'ai', content: res.reply, actions: res.actions })
    }
  } catch (e: any) {
    messages.value.push({ role: 'ai', content: '语音识别失败' })
  }
  scrollToBottom()
}

function executeAction(action: any) {
  uni.showToast({ title: `执行: ${action.label || action.type}`, icon: 'none' })
}
</script>

<style scoped>
.page { display: flex; flex-direction: column; height: 100vh; background: #f5f5f5; }
.header { background: #fff; border-bottom: 1rpx solid #eee; }
.header-content { padding: 24rpx 32rpx; }
.page-title { font-size: 36rpx; font-weight: bold; color: #1a1d23; }

.message-list { flex: 1; padding: 24rpx; }
.message-wrap { margin-bottom: 24rpx; }
.message { display: flex; flex-direction: column; }
.message.user { align-items: flex-end; }
.message.ai { align-items: flex-start; }
.bubble { max-width: 75%; padding: 20rpx 28rpx; border-radius: 20rpx; }
.user-bubble { background: #4361ee; border-bottom-right-radius: 4rpx; }
.ai-bubble { background: #ffffff; border-bottom-left-radius: 4rpx; box-shadow: 0 2rpx 8rpx rgba(0,0,0,0.06); }
.message.user .bubble-text { color: #ffffff; font-size: 28rpx; line-height: 1.5; }
.message.ai .bubble-text { color: #333333; font-size: 28rpx; line-height: 1.5; }

.action-cards { display: flex; flex-wrap: wrap; gap: 12rpx; margin-top: 12rpx; }
.action-card {
  background: #eef0ff; border: 1rpx solid #4361ee;
  border-radius: 12rpx; padding: 12rpx 24rpx;
}
.action-card-text { font-size: 24rpx; color: #4361ee; }

.input-area {
  background: #ffffff; padding: 16rpx 24rpx;
  padding-bottom: calc(16rpx + env(safe-area-inset-bottom));
  border-top: 1rpx solid #eeeeee;
}
.input-row { display: flex; align-items: center; gap: 16rpx; }
.voice-btn {
  width: 72rpx; height: 72rpx; border-radius: 50%;
  background: #f5f5f5; display: flex; align-items: center; justify-content: center;
}
.voice-btn.recording { background: #ef4444; }
.voice-icon { font-size: 32rpx; }
.chat-input {
  flex: 1; height: 72rpx; background: #f5f5f5;
  border-radius: 36rpx; padding: 0 28rpx; font-size: 28rpx;
}
.send-btn {
  width: 72rpx; height: 72rpx; border-radius: 50%;
  background: #4361ee; display: flex; align-items: center; justify-content: center;
}
.send-icon { color: #fff; font-size: 32rpx; }
</style>
