import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { conversationApi, createConversationWs } from '@/api'
import { deviceApi } from '@/api'
import { WebSocketManager } from '@/utils/websocket'
import { useAuthStore } from './auth'
import { useNotificationsStore } from './notifications'

export type ConversationRole = 'user' | 'ai' | 'system'
export type SendState = 'idle' | 'sending' | 'streaming' | 'error'

export interface ConversationAction {
  type?: string
  action?: string
  command?: string
  params?: Record<string, unknown>
  device_id?: string
  status?: string
  command_id?: string
  result_message?: string
  label?: string
  name?: string
  url?: string
  page?: string
}

export interface ConversationMessage {
  id: string
  role: ConversationRole
  content: string
  conversationId?: string
  actions?: ConversationAction[]
  createdAt: number
  streaming?: boolean
}

export interface ConversationSummary {
  id: string
  title?: string
  last_message?: string
  created_at: string
  pinned?: boolean
}

interface ConversationHistoryResponse {
  messages?: Array<{ role?: string; content?: string; actions?: ConversationAction[] }>
}

interface ConversationListResponse {
  conversations?: Array<ConversationSummary | Record<string, unknown>>
  total?: number
}

interface ChatResponse {
  reply: string
  conversation_id: string
  actions?: ConversationAction[]
}

function unwrapData<T>(value: T | { data?: T }): T {
  if (value && typeof value === 'object' && 'data' in value) return (value as { data?: T }).data as T
  return value as T
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

function normalizeRole(role: string | undefined): ConversationRole {
  if (role === 'assistant' || role === 'ai') return 'ai'
  if (role === 'system') return 'system'
  return 'user'
}

function normalizeSummary(raw: ConversationSummary | Record<string, unknown>): ConversationSummary {
  const record = raw as Record<string, unknown>
  const id = String(record.id || record.conversation_id || '')
  return {
    id,
    title: typeof record.title === 'string' ? record.title : undefined,
    last_message: typeof record.last_message === 'string' ? record.last_message : undefined,
    created_at: typeof record.created_at === 'string' ? record.created_at : new Date().toISOString(),
    pinned: Boolean(record.pinned),
  }
}

export const useConversationStore = defineStore('conversation', () => {
  const activeConversationId = ref<string | null>(null)
  const messages = ref<ConversationMessage[]>([])
  const conversations = ref<ConversationSummary[]>([])
  const historyCache = ref<Record<string, ConversationMessage[]>>({})
  const sendState = ref<SendState>('idle')
  const wsConnected = ref(false)
  const loadingHistory = ref(false)
  const error = ref<string | null>(null)

  let ws: WebSocketManager | null = null

  const isSending = computed(() => sendState.value === 'sending' || sendState.value === 'streaming')
  const activeMessages = computed(() => messages.value)
  const latestMessage = computed(() => messages.value[messages.value.length - 1] ?? null)

  function newMessage(role: ConversationRole, content: string, extra: Partial<ConversationMessage> = {}): ConversationMessage {
    return {
      id: `msg-${Date.now()}-${messages.value.length}`,
      role,
      content,
      conversationId: activeConversationId.value ?? undefined,
      createdAt: Date.now(),
      ...extra,
    }
  }

  function setActiveConversation(id: string | null): void {
    activeConversationId.value = id
    messages.value = id && historyCache.value[id] ? [...historyCache.value[id]] : []
  }

  function appendMessage(message: ConversationMessage): void {
    messages.value.push(message)
    if (message.conversationId) {
      historyCache.value[message.conversationId] = [...messages.value]
    }
  }

  function replaceLastStreaming(content: string, actions?: ConversationAction[]): void {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'ai' && last.streaming) {
      last.content = content
      if (actions) last.actions = actions
      return
    }
    appendMessage(newMessage('ai', content, { actions, streaming: true }))
  }

  async function loadConversationList(limit = 20): Promise<ConversationSummary[]> {
    loadingHistory.value = true
    error.value = null
    try {
      const result = await conversationApi.listConversations(limit)
      const data = unwrapData<ConversationListResponse>(result)
      conversations.value = (data.conversations || []).map(normalizeSummary).filter(item => item.id)
      return conversations.value
    } catch (err) {
      const message = getErrorMessage(err, '加载对话列表失败')
      error.value = message
      useNotificationsStore().push({ title: '对话列表加载失败', message, severity: 'error' })
      throw err
    } finally {
      loadingHistory.value = false
    }
  }

  async function loadHistory(conversationId: string, page = 1, limit = 50): Promise<ConversationMessage[]> {
    loadingHistory.value = true
    error.value = null
    try {
      const result = await conversationApi.getHistory(conversationId, page, limit)
      const data = unwrapData<ConversationHistoryResponse>(result)
      const normalized = (data.messages || []).map((message, index) => ({
        id: `${conversationId}-${page}-${index}`,
        role: normalizeRole(message.role),
        content: message.content || '',
        conversationId,
        actions: message.actions,
        createdAt: Date.now() + index,
      }))
      historyCache.value[conversationId] = normalized
      activeConversationId.value = conversationId
      messages.value = [...normalized]
      return normalized
    } catch (err) {
      const message = getErrorMessage(err, '加载对话历史失败')
      error.value = message
      useNotificationsStore().push({ title: '对话历史加载失败', message, severity: 'error' })
      throw err
    } finally {
      loadingHistory.value = false
    }
  }

  async function bootstrapLatestConversation(): Promise<void> {
    const list = await loadConversationList(1)
    if (list[0]) {
      await loadHistory(list[0].id, 1, 100)
    } else {
      messages.value = [newMessage('ai', '你好！我是 AC_FS32 智巡助手，有什么可以帮你控制小车？')]
    }
  }

  function handleWsMessage(payload: Record<string, unknown>): void {
    switch (payload.type) {
      case 'thinking':
        sendState.value = 'streaming'
        appendMessage(newMessage('ai', '', { streaming: true }))
        break
      case 'chunk': {
        const last = messages.value[messages.value.length - 1]
        if (last && last.streaming) last.content += String(payload.content || '')
        break
      }
      case 'chunk_replace':
        replaceLastStreaming(String(payload.content || ''))
        break
      case 'reply': {
        const reply = String(payload.reply || '')
        const actions = Array.isArray(payload.actions) ? payload.actions as ConversationAction[] : []
        replaceLastStreaming(reply, actions)
        const last = messages.value[messages.value.length - 1]
        if (last) last.streaming = false
        if (typeof payload.conversation_id === 'string') activeConversationId.value = payload.conversation_id
        sendState.value = 'idle'
        break
      }
      case 'action_result':
        updateActionResult(payload)
        break
      case 'error': {
        const message = String(payload.error || '未知错误')
        error.value = message
        appendMessage(newMessage('ai', `抱歉，请求失败：${message}`))
        sendState.value = 'error'
        break
      }
    }
  }

  function updateActionResult(payload: Record<string, unknown>): void {
    const commandId = payload.command_id
    if (typeof commandId !== 'string') return
    messages.value.forEach(message => {
      message.actions?.forEach(action => {
        if (action.command_id === commandId) {
          action.status = typeof payload.status === 'string' ? payload.status : action.status
          action.result_message = typeof payload.message === 'string' ? payload.message : action.result_message
        }
      })
    })
  }

  function connectWs(deviceId: string = 'default'): WebSocketManager | null {
    if (ws?.isConnected) return ws
    const auth = useAuthStore()
    const activeToken = auth.token || uni.getStorageSync('token') || ''
    if (!activeToken) return null
    ws = createConversationWs(deviceId, activeToken, {
      onConnect: () => {
        wsConnected.value = true
        ws?.send({ type: 'subscribe_actions' })
      },
      onClose: () => { wsConnected.value = false },
      onMessage: handleWsMessage,
    })
    ws.connect()
    return ws
  }

  function disconnectWs(): void {
    ws?.close()
    ws = null
    wsConnected.value = false
  }

  async function sendText(text: string, deviceId?: string): Promise<void> {
    const trimmed = text.trim()
    if (!trimmed || isSending.value) return
    appendMessage(newMessage('user', trimmed))
    sendState.value = 'sending'
    error.value = null

    const socket = connectWs(deviceId || 'default')
    if (socket?.isConnected) {
      socket.send({ type: 'message', content: trimmed, conversation_id: activeConversationId.value || undefined })
      return
    }

    try {
      const result = await conversationApi.chat({
        message: trimmed,
        device_id: deviceId,
        conversation_id: activeConversationId.value || undefined,
      })
      const data = unwrapData<ChatResponse>(result)
      activeConversationId.value = data.conversation_id
      appendMessage(newMessage('ai', data.reply, { conversationId: data.conversation_id, actions: data.actions }))
      sendState.value = 'idle'
    } catch (err) {
      const message = getErrorMessage(err, '消息发送失败')
      error.value = message
      sendState.value = 'error'
      appendMessage(newMessage('ai', `抱歉，请求失败：${message}`))
      useNotificationsStore().push({ title: '消息发送失败', message, severity: 'error' })
      throw err
    }
  }

  async function executeAction(action: ConversationAction): Promise<void> {
    if (action.status) return
    if (action.type === 'device_control') {
      const deviceId = action.device_id || 'default'
      await deviceApi.sendAction(deviceId, action.action || action.command || 'move.stop', action.params || {})
    } else if (action.type === 'command') {
      await sendText(action.command || action.label || '')
    }
  }

  async function deleteConversation(conversationId: string): Promise<void> {
    await conversationApi.deleteConversation(conversationId)
    conversations.value = conversations.value.filter(item => item.id !== conversationId)
    delete historyCache.value[conversationId]
    if (activeConversationId.value === conversationId) setActiveConversation(null)
  }

  function clearLocalConversation(): void {
    activeConversationId.value = null
    messages.value = [newMessage('ai', '你好！我是 AC_FS32 智巡助手，有什么可以帮你控制小车？')]
    sendState.value = 'idle'
    error.value = null
  }

  return {
    activeConversationId,
    messages,
    conversations,
    historyCache,
    sendState,
    wsConnected,
    loadingHistory,
    error,
    isSending,
    activeMessages,
    latestMessage,
    setActiveConversation,
    appendMessage,
    loadConversationList,
    loadHistory,
    bootstrapLatestConversation,
    handleWsMessage,
    connectWs,
    disconnectWs,
    sendText,
    executeAction,
    deleteConversation,
    clearLocalConversation,
  }
})
