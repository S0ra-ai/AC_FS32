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
import { useAuthStore } from '@/store/auth'

const statusBarHeight = getStatusBarHeight()
const authStore = useAuthStore()
const inputText = ref('')
const isRecording = ref(false)
const scrollTarget = ref('')
const conversationId = ref<string | null>(null)

interface Message {
  role: 'user' | 'ai'
  content: string
  actions?: any[]
}

const messages = ref<Message[]>([])

let recorder: UniApp.RecorderManager | null = null

onMounted(async () => {
  await loadHistory()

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

async function loadHistory() {
  const userId = authStore.user?.id
  if (userId) {
    try {
      // 从 API 加载最近的会话
      const listRes = await conversationApi.listConversations(userId, 1) as any
      const data = listRes?.data || listRes
      if (data?.conversations?.length > 0) {
        const lastConv = data.conversations[0]
        conversationId.value = lastConv.conversation_id

        // 加载该会话的历史消息
        const histRes = await conversationApi.getHistory(
          lastConv.conversation_id, userId, 1, 100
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
        if (conversationId.value && userId) {
          try {
            await conversationApi.deleteConversation(conversationId.value, userId)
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

  const userId = authStore.user?.id
  try {
    const res = await conversationApi.chat({
      message: text,
      user_id: userId,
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
        const cmdRes = await conversationApi.chat({
          message: action.command || action.label,
          user_id: authStore.user?.id,
          conversation_id: conversationId.value || undefined,
        }) as any
        const cmdData = cmdRes?.data || cmdRes
        if (cmdData.conversation_id) {
          conversationId.value = cmdData.conversation_id
        }
        messages.value.push({ role: 'ai', content: cmdData.reply, actions: cmdData.actions })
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
