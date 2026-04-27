import http, { buildApiUrl, getAuthToken } from '../request'
import { WebSocketManager, getWsBaseUrl } from '../../utils/websocket'
import type {
  ChatRequest,
  ChatResponse,
  ConversationAction,
  ConversationHistoryResponse,
  ConversationListResponse,
} from '../types'

export type {
  ChatRequest,
  ChatResponse,
  ConversationAction,
  ConversationHistoryResponse,
  ConversationListResponse,
}

function parseUploadResponse(data: string): ChatResponse {
  const parsed = JSON.parse(data) as unknown
  if (typeof parsed === 'object' && parsed !== null && 'reply' in parsed && 'conversation_id' in parsed) {
    return parsed as ChatResponse
  }
  throw new Error('语音上传响应格式不正确')
}

export const conversationApi = {
  chat: (data: ChatRequest) =>
    http.post<ChatResponse>('/api/conversation/chat', data),

  uploadVoice: (filePath: string, deviceId?: string): Promise<ChatResponse> => {
    const token = getAuthToken()
    return new Promise((resolve, reject) => {
      uni.uploadFile({
        url: buildApiUrl('/api/conversation/voice/upload'),
        filePath,
        name: 'file',
        formData: deviceId ? { device_id: deviceId } : {},
        header: token ? { Authorization: `Bearer ${token}` } : {},
        success: (res) => {
          if (res.statusCode >= 200 && res.statusCode < 300) {
            try {
              resolve(parseUploadResponse(res.data))
            } catch (error) {
              reject(error)
            }
            return
          }
          reject(new Error(`语音上传失败 (${res.statusCode})`))
        },
        fail: (err) => reject(new Error(err.errMsg || '语音上传失败')),
      })
    })
  },

  listConversations: (limit = 20) =>
    http.get<ConversationListResponse>('/api/conversation/history/list', { limit }),

  getConversations: async () => {
    const result = await http.get<ConversationListResponse>('/api/conversation/history/list')
    return { data: result.conversations || [] }
  },

  getHistory: (conversationId: string, page = 1, limit = 50) =>
    http.get<ConversationHistoryResponse>('/api/conversation/history', {
      conversation_id: conversationId,
      page,
      limit,
    }),

  getActionResults: (conversationId: string, limit = 50) =>
    http.get<{ actions: ConversationAction[]; total: number }>(`/api/conversation/history/${encodeURIComponent(conversationId)}/actions`, { limit }),

  deleteConversation: (conversationId: string) =>
    http.del<{ message: string; conversation_id: string; deleted_count?: number }>(`/api/conversation/history/${encodeURIComponent(conversationId)}`),

  exportConversation: (conversationId: string, format: 'pdf' | 'txt' = 'txt') =>
    http.post('/api/conversations/export', { conversation_id: conversationId, format }),
}

export const conversation = conversationApi

export function createConversationWs(
  deviceId: string,
  token: string,
  options?: {
    onMessage?: (data: Record<string, unknown>) => void
    onConnect?: () => void
    onClose?: () => void
  },
): WebSocketManager {
  return new WebSocketManager({
    url: `${getWsBaseUrl()}/api/conversation/ws/${encodeURIComponent(deviceId)}?token=${encodeURIComponent(token)}`,
    onMessage: options?.onMessage,
    onConnect: options?.onConnect,
    onClose: options?.onClose,
    reconnect: true,
    pingInterval: 30000,
  })
}
