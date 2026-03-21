<template>
  <view class="page">
    <tm-navbar title="AI 对话" :showNavBack="false" />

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
</style>
