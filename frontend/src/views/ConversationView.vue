<template>
  <div class="conversation-page">
    <div class="page-header">
      <h2>智能对话</h2>
      <el-select
        v-model="selectedDevice"
        placeholder="关联设备（可选）"
        clearable
        size="small"
        style="width: 200px;"
      >
        <el-option
          v-for="d in deviceStore.devices"
          :key="d.device_id"
          :label="d.name"
          :value="d.device_id"
        />
      </el-select>
    </div>

    <el-card class="chat-card">
      <!-- 消息列表 -->
      <div ref="messageListRef" class="message-list">
        <el-empty v-if="!messages.length" description="开始和 AI 助手对话吧" />
        <div
          v-for="(msg, idx) in messages"
          :key="idx"
          class="message-wrapper"
          :class="msg.role === 'user' ? 'msg-right' : 'msg-left'"
        >
          <!-- 执行动作卡片 -->
          <template v-if="msg.action">
            <div class="action-card">
              <el-icon><Operation /></el-icon>
              <span>执行动作: {{ msg.action.type }}</span>
              <el-tag size="small" :type="msg.action.success ? 'success' : 'danger'">
                {{ msg.action.success ? '成功' : '失败' }}
              </el-tag>
            </div>
          </template>
          <!-- 普通消息气泡 -->
          <template v-else>
            <div class="message-bubble" :class="msg.role">
              {{ msg.content }}
            </div>
          </template>
        </div>
      </div>

      <!-- 输入区 -->
      <div class="chat-input">
        <el-button
          :icon="Microphone"
          :type="isRecording ? 'danger' : 'default'"
          circle
          @click="toggleVoice"
          :title="isRecording ? '停止录音' : '语音输入'"
        />
        <el-input
          v-model="inputText"
          placeholder="输入消息..."
          @keyup.enter="sendMessage"
          clearable
        />
        <el-button type="primary" :icon="Promotion" @click="sendMessage" :loading="sending">
          发送
        </el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted, onUnmounted } from 'vue'
import { useDeviceStore } from '@/stores/device'
import { ElMessage } from 'element-plus'
import { Microphone, Promotion, Operation } from '@element-plus/icons-vue'
import axios from 'axios'

const deviceStore = useDeviceStore()

const selectedDevice = ref('')
const inputText = ref('')
const sending = ref(false)
const isRecording = ref(false)
const messageListRef = ref(null)
const messages = ref([])

let mediaRecorder = null
let audioChunks = []

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text) return

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  scrollToBottom()

  sending.value = true
  try {
    const payload = { message: text }
    if (selectedDevice.value) payload.device_id = selectedDevice.value

    const res = await axios.post('/api/conversation', payload, {
      headers: { Authorization: `Bearer ${localStorage.getItem('token')}` },
    })

    const data = res.data
    messages.value.push({ role: 'assistant', content: data.reply })

    if (data.actions && data.actions.length) {
      data.actions.forEach((action) => {
        messages.value.push({ role: 'system', action })
      })
    }
  } catch {
    messages.value.push({ role: 'assistant', content: '抱歉，请求处理失败，请稍后重试。' })
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

async function toggleVoice() {
  if (isRecording.value) {
    stopRecording()
  } else {
    await startRecording()
  }
}

async function startRecording() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    audioChunks = []

    const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : 'audio/webm'

    mediaRecorder = new MediaRecorder(stream, { mimeType })

    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) audioChunks.push(e.data)
    }

    mediaRecorder.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop())
      if (!audioChunks.length) return
      const blob = new Blob(audioChunks, { type: mimeType })
      await sendVoiceMessage(blob)
    }

    mediaRecorder.start()
    isRecording.value = true
    ElMessage.info('录音中...再次点击停止')
  } catch (err) {
    ElMessage.error('无法访问麦克风，请检查浏览器权限')
    console.error('[Voice] 麦克风访问失败:', err)
  }
}

function stopRecording() {
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
  isRecording.value = false
}

async function sendVoiceMessage(blob) {
  messages.value.push({ role: 'user', content: '🎤 [语音消息]' })
  scrollToBottom()

  sending.value = true
  try {
    const formData = new FormData()
    formData.append('file', blob, 'recording.webm')
    if (selectedDevice.value) formData.append('device_id', selectedDevice.value)

    const res = await axios.post('/api/conversation/voice/upload', formData, {
      headers: {
        Authorization: `Bearer ${localStorage.getItem('token')}`,
        'Content-Type': 'multipart/form-data',
      },
    })

    const data = res.data
    messages.value.push({ role: 'assistant', content: data.reply })
    playTTS(data.reply)

    if (data.actions && data.actions.length) {
      data.actions.forEach((action) => {
        messages.value.push({ role: 'system', action })
      })
    }
  } catch {
    messages.value.push({ role: 'assistant', content: '语音识别失败，请重试。' })
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

function playTTS(text) {
  if (!text || !window.speechSynthesis) return
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'zh-CN'
  utterance.rate = 1.0
  window.speechSynthesis.speak(utterance)
}

function scrollToBottom() {
  nextTick(() => {
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight
    }
  })
}

onMounted(() => {
  deviceStore.fetchDevices()
})

onUnmounted(() => {
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
})
</script>

<style scoped>
.conversation-page h2 {
  margin: 0;
  color: #303133;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.chat-card {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 180px);
}

.chat-card :deep(.el-card__body) {
  display: flex;
  flex-direction: column;
  flex: 1;
  padding: 0;
  overflow: hidden;
}

.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.message-wrapper {
  display: flex;
}

.msg-right {
  justify-content: flex-end;
}

.msg-left {
  justify-content: flex-start;
}

.message-bubble {
  max-width: 70%;
  padding: 10px 16px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.message-bubble.user {
  background-color: #409eff;
  color: #fff;
  border-bottom-right-radius: 4px;
}

.message-bubble.assistant {
  background-color: #f0f0f0;
  color: #303133;
  border-bottom-left-radius: 4px;
}

.action-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  background-color: #fafafa;
  font-size: 13px;
  color: #606266;
}

.chat-input {
  display: flex;
  gap: 8px;
  padding: 16px 20px;
  border-top: 1px solid #e4e7ed;
  align-items: center;
}

.chat-input .el-button.is-circle[type="danger"] {
  animation: pulse 1s infinite;
}

@keyframes pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.4); }
  50% { box-shadow: 0 0 0 8px rgba(245, 108, 108, 0); }
}
</style>
