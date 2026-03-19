<template>
  <div class="voice-ai-chat">
    <!-- Playful Header -->
    <header class="chat-header">
      <div class="header-left">
        <h2>语音小助手</h2>
        <div class="device-status" v-if="devices.length > 0">
          <span class="dot" :class="{ online: primaryDeviceOnline }"></span>
          <select v-model="selectedDeviceId" class="transparent-select">
            <option v-for="d in devices" :key="d.device_id" :value="d.device_id">
              {{ d.device_name || d.device_id }}
            </option>
          </select>
        </div>
        <div class="no-device" v-else-if="!loadingDevices">未绑定设备</div>
      </div>
    </header>

    <!-- Main Conversation Area -->
    <div class="chat-feed" ref="chatAreaRef">
      <div class="chat-welcome" v-if="chatHistory.length === 0">
        <div class="welcome-icon">🐶</div>
        <h3>汪汪！我是助手</h3>
        <p>你可以让我给设备发送指令<br/>例如“开始训练”或“鼓励我一下”</p>
      </div>

      <!-- Message List -->
      <div 
        v-for="(msg, idx) in chatHistory" 
        :key="idx" 
        class="message-row"
        :class="msg.role"
      >
        <div class="avatar ai-avatar" v-if="msg.role === 'bot'">🐶</div>
        
        <div class="message-content">
          <div class="message-bubble">{{ msg.text }}</div>
        </div>
      </div>

      <!-- Thinking Indicator -->
      <div class="message-row bot" v-if="thinking">
        <div class="avatar ai-avatar">🐶</div>
        <div class="message-content">
          <div class="message-bubble typing-indicator">
            <span></span><span></span><span></span>
          </div>
        </div>
      </div>
    </div>

    <!-- Bottom Input Area (Soft Island) -->
    <div class="input-island-wrapper">
      <!-- Quick Actions (Scrollable above input) -->
      <div class="suggestions-bar" v-if="commands.length > 0 && !isRecording">
        <button 
          v-for="(cmd, index) in commands.slice(0, 6)" 
          :key="cmd" 
          class="suggestion-chip"
          :class="'chip-color-' + (index % 4)"
          @click="sendQuickCommand(cmd)"
          :disabled="thinking || !selectedDeviceId"
        >
          {{ cmd }}
        </button>
      </div>

      <!-- The Input Island -->
      <div class="input-island" :class="{ focused: isInputFocused, recording: isRecording }">
        <div class="recording-state" v-if="isRecording">
          <div class="wave">
            <span style="--d:0.1s"></span><span style="--d:0.3s"></span><span style="--d:0.5s"></span><span style="--d:0.2s"></span>
          </div>
          <span class="live-text">{{ recognizedText || '正在听你说...' }}</span>
        </div>

        <input
          v-if="!isRecording"
          ref="cmdInput"
          v-model="textInput"
          type="text"
          placeholder="打字，或长按麦克风..."
          @focus="isInputFocused = true"
          @blur="isInputFocused = false"
          @keyup.enter="sendTextCommand"
          :disabled="!selectedDeviceId || thinking"
        />

        <div class="island-actions">
          <button 
            v-if="textInput && !isRecording" 
            class="island-btn send" 
            @click="sendTextCommand"
          >
            发送
          </button>
          
          <button
            v-else
            class="island-btn mic"
            :class="{ active: isRecording }"
            @mousedown="startRecording"
            @mouseup="stopRecording"
            @mouseleave="stopRecording"
            @touchstart.prevent="startRecording"
            @touchend.prevent="stopRecording"
            :disabled="!selectedDeviceId || thinking"
          >
            <span v-if="!isRecording">🎙️</span>
            <div class="stop-square" v-else></div>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { getMyDevices, getVoiceCommands, sendVoiceCommand } from '../../api/v4Api'

const devices = ref([])
const commands = ref([])
const loadingDevices = ref(true)
const selectedDeviceId = ref('')
const chatHistory = ref([])
const thinking = ref(false)
const isRecording = ref(false)
const recognizedText = ref('')
const textInput = ref('')
const isInputFocused = ref(false)
const cmdInput = ref(null)
const chatAreaRef = ref(null)

let recognition = null
const user = JSON.parse(localStorage.getItem('user') || '{}')
const userId = user.studentId || user.id || user.username || ''

const primaryDeviceOnline = computed(() => {
  const d = devices.value.find(d => d.device_id === selectedDeviceId.value)
  return (d?.online_status || d?.status || 'offline') === 'online'
})

const now = () => new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })

const addMessage = (role, text) => {
  chatHistory.value.push({ role, text, time: now() })
  if (chatHistory.value.length > 100) chatHistory.value.shift()
  scrollToBottom()
}

const scrollToBottom = () => {
  nextTick(() => {
    if (chatAreaRef.value) {
      chatAreaRef.value.scrollTop = chatAreaRef.value.scrollHeight + 100 
    }
  })
}

const loadDevices = async () => {
  loadingDevices.value = true
  try {
    const res = await getMyDevices()
    if (res.code === 200) {
      devices.value = res.data || []
      selectedDeviceId.value = devices.value[0]?.device_id || ''
    }
  } catch (err) {
    addMessage('bot', `设备列表加载失败：${err.message}`)
  } finally {
    loadingDevices.value = false
  }
}

const loadCommands = async () => {
  try {
    const res = await getVoiceCommands()
    if (res.code === 200) {
      commands.value = res.data?.commands || []
    }
  } catch (err) {
    console.warn('获取快捷指令失败', err)
  }
}

const initSpeechRecognition = () => {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition
  if (!SR) return

  recognition = new SR()
  recognition.lang = 'zh-CN'
  recognition.continuous = true
  recognition.interimResults = true

  recognition.onresult = (event) => {
    recognizedText.value = Array.from(event.results).map((r) => r[0].transcript).join('')
  }

  recognition.onend = () => {
    const text = recognizedText.value.trim()
    isRecording.value = false
    recognizedText.value = ''
    if (text) {
      submitCommand(text)
    }
  }

  recognition.onerror = () => {
    isRecording.value = false
    recognizedText.value = ''
    addMessage('bot', '我没听清，您可以再试一次或文字输入。')
  }
}

const submitCommand = async (text) => {
  if (!text || !selectedDeviceId.value) return

  addMessage('user', text)
  thinking.value = true
  scrollToBottom()

  try {
    const res = await sendVoiceCommand({
      text,
      deviceId: selectedDeviceId.value,
      userId
    })
    const payload = res.data || {}
    if (payload.success) {
      addMessage('bot', payload.response_text || payload.message || '指令执行中。')
    } else {
      addMessage('bot', payload.response_text || payload.message || '我没有理解这个指令。')
    }
  } catch (err) {
    addMessage('bot', `网络有点问题：${err.message || '请重试'}`)
  } finally {
    thinking.value = false
  }
}

const sendQuickCommand = (text) => submitCommand(text)

const sendTextCommand = async () => {
  const text = textInput.value.trim()
  if (!text) return
  textInput.value = ''
  cmdInput.value?.blur()
  await submitCommand(text)
}

const startRecording = () => {
  if (!recognition || isRecording.value || !selectedDeviceId.value) return
  recognizedText.value = ''
  try {
    recognition.start()
    isRecording.value = true
  } catch (err) {
    console.error(err)
  }
}

const stopRecording = () => {
  if (recognition && isRecording.value) {
    recognition.stop()
  }
}

onMounted(async () => {
  await Promise.all([loadDevices(), loadCommands()])
  initSpeechRecognition()
})

onBeforeUnmount(() => {
  if (recognition) recognition.abort()
})
</script>

<style scoped>
/* Playful Native App Aesthetics */
.voice-ai-chat {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 64px);
  background: #f7f8fa; /* Matches Dashboard */
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  width: 100%;
  max-width: 800px;
  margin: 0 auto;
  position: relative;
  overflow: hidden;
}

/* Header */
.chat-header {
  position: sticky;
  top: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 24px;
  background: white;
  border-bottom: 1px solid #eaedf0;
  z-index: 30;
  border-radius: 0 0 24px 24px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.02);
}

.header-left h2 {
  font-size: 18px;
  font-weight: 800;
  color: #1E293B;
  margin: 0 0 6px;
}

.device-status {
  display: flex;
  align-items: center;
  gap: 6px;
  background: #F1F5F9;
  padding: 4px 12px;
  border-radius: 999px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #94A3B8;
}
.dot.online {
  background: #10B981;
}

.transparent-select {
  border: none;
  background: transparent;
  color: #475569;
  font-size: 13px;
  font-weight: 600;
  outline: none;
  cursor: pointer;
  padding: 0;
}

.no-device {
  font-size: 13px;
  color: #EF4444;
  background: #FEF2F2;
  padding: 4px 10px;
  border-radius: 999px;
  font-weight: 600;
}

/* Chat Feed */
.chat-feed {
  flex: 1;
  overflow-y: auto;
  padding: 32px 24px 180px; 
  display: flex;
  flex-direction: column;
  gap: 20px;
  scroll-behavior: smooth;
}

/* Welcome UI */
.chat-welcome {
  text-align: center;
  padding: 40px 20px;
  margin: auto;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.welcome-icon {
  font-size: 64px;
  margin-bottom: 20px;
  animation: bounceSoft 2s infinite ease-in-out;
}
@keyframes bounceSoft {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-10px); }
}

.chat-welcome h3 {
  font-size: 22px;
  font-weight: 800;
  color: #1E293B;
  margin: 0 0 12px;
}
.chat-welcome p {
  color: #64748B;
  font-size: 14px;
  line-height: 1.6;
  max-width: 320px;
  margin: 0 auto;
}

/* Message Rows - Friendly Toy Style */
.message-row {
  display: flex;
  gap: 12px;
  width: 100%;
  animation: popIn 0.3s cubic-bezier(0.18, 0.89, 0.32, 1.28) forwards;
}

@keyframes popIn {
  0% { opacity: 0; transform: scale(0.95) translateY(10px); }
  100% { opacity: 1; transform: scale(1) translateY(0); }
}

.message-row.user {
  justify-content: flex-end;
}

.avatar {
  width: 40px;
  height: 40px;
  border-radius: 16px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  background: white;
  box-shadow: 0 4px 12px rgba(0,0,0,0.04);
}

.message-content {
  max-width: 75%; 
}
.message-row.user .message-content {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.message-bubble {
  font-size: 15px;
  line-height: 1.5;
  padding: 14px 20px;
  border-radius: 24px;
  font-weight: 500;
  box-shadow: 0 4px 12px rgba(0,0,0,0.02);
}

.message-row.bot .message-bubble {
  background: white;
  color: #1E293B;
  border-top-left-radius: 6px;
}

.message-row.user .message-bubble {
  background: #1890ff; /* Platform Blue */
  color: #FFFFFF;
  border-top-right-radius: 6px;
  box-shadow: 0 4px 16px rgba(24, 144, 255, 0.2);
}

/* Typing Indicator */
.typing-indicator {
  display: flex;
  align-items: center;
  gap: 5px;
  height: 24px;
  padding: 6px 16px !important;
}
.typing-indicator span {
  display: block;
  width: 8px;
  height: 8px;
  background-color: #CBD5E1;
  border-radius: 50%;
  animation: typing 1.4s infinite ease-in-out both;
}
.typing-indicator span:nth-child(1) { animation-delay: -0.32s; }
.typing-indicator span:nth-child(2) { animation-delay: -0.16s; }
@keyframes typing {
  0%, 80%, 100% { transform: translateY(0); opacity: 0.5; }
  40% { transform: translateY(-4px); opacity: 1; }
}

/* Bottom Area Wrapper */
.input-island-wrapper {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  width: 100%;
  box-sizing: border-box;
  padding: 0 20px 24px;
  background: linear-gradient(180deg, rgba(247,248,250,0) 0%, rgba(247,248,250,1) 30%);
  z-index: 20;
}

/* Playful Suggestions */
.suggestions-bar {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding-bottom: 16px;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}
.suggestions-bar::-webkit-scrollbar { display: none; }

.suggestion-chip {
  padding: 10px 18px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
  border: none;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(0,0,0,0.03);
  transition: transform 0.2s cubic-bezier(0.18, 0.89, 0.32, 1.28);
}
.suggestion-chip:active {
  transform: scale(0.92);
}

.chip-color-0 { background: #EEF2FF; color: #4338CA; }
.chip-color-1 { background: #ECFDF5; color: #047857; }
.chip-color-2 { background: #FFF7ED; color: #C2410C; }
.chip-color-3 { background: #FEF2F2; color: #B91C1C; }

/* The Soft Input Island */
.input-island {
  display: flex;
  align-items: center;
  width: 100%;
  box-sizing: border-box;
  background: white;
  border-radius: 999px; /* Pill shape */
  padding: 8px 10px 8px 24px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.05);
  border: 1px solid #eaedf0;
  transition: all 0.3s cubic-bezier(0.18, 0.89, 0.32, 1.28);
}
.input-island.focused {
  box-shadow: 0 12px 36px rgba(24, 144, 255, 0.15);
  border-color: #BFDBFE;
  transform: translateY(-4px);
}
.input-island.recording {
  border-color: #FECACA;
  background: #FEF2F2;
  box-shadow: 0 12px 36px rgba(239, 68, 68, 0.2);
}

.input-island input {
  flex: 1;
  border: none;
  height: 44px;
  font-size: 16px;
  font-weight: 500;
  color: #1E293B;
  outline: none;
  background: transparent;
}
.input-island input::placeholder {
  color: #94A3B8;
  font-weight: 400;
}

.island-actions {
  display: flex;
  align-items: center;
}

/* Toy-like Action Buttons */
.island-btn {
  height: 46px;
  border-radius: 999px;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-weight: 700;
  font-size: 15px;
  transition: all 0.2s cubic-bezier(0.18, 0.89, 0.32, 1.28);
}
.island-btn:active:not(:disabled) {
  transform: scale(0.9);
}

.island-btn.send {
  background: #1890ff;
  color: white;
  padding: 0 24px;
  box-shadow: 0 4px 12px rgba(24, 144, 255, 0.3);
}

.island-btn.mic {
  width: 46px;
  background: #F1F5F9;
  font-size: 20px;
}
.island-btn.mic.active {
  background: #ef4444; /* Platform Red */
  color: white;
  box-shadow: 0 4px 16px rgba(239, 68, 68, 0.4);
  transform: scale(1.05);
}
.island-btn:disabled {
  opacity: 0.5;
  background: #F1F5F9;
  color: #94A3B8;
  box-shadow: none;
}

.stop-square {
  width: 16px;
  height: 16px;
  background: white;
  border-radius: 4px;
}

/* Playful Wave */
.recording-state {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 40px;
}
.wave {
  display: flex;
  align-items: center;
  gap: 4px;
}
.wave span {
  display: block;
  width: 4px;
  height: 12px;
  background: #ef4444;
  border-radius: 4px;
  animation: wave-anim 0.8s infinite ease-in-out;
  animation-delay: var(--d);
}
@keyframes wave-anim {
  0%, 100% { height: 12px; }
  50% { height: 28px; }
}
.live-text {
  font-size: 15px;
  color: #ef4444;
  font-weight: 700;
}

@media (max-width: 640px) {
  .chat-feed {
    padding: 24px 16px 140px;
  }
  .input-island-wrapper {
    padding: 0 16px 16px;
  }
}
</style>
