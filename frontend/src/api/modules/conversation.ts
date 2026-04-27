import http from '../request'
import { WebSocketManager, getWsBaseUrl } from '../../utils/websocket'

export const conversationApi = {
  chat: (data: { message: string; device_id?: string; conversation_id?: string }) =>
    http.post<{ reply: string; conversation_id: string; actions?: any[] }>('/api/conversation/chat', data),

  uploadVoice: (filePath: string, deviceId?: string) => {
    const baseUrl = uni.getStorageSync('api_base_url') || 'http://localhost:8000'
    const token = uni.getStorageSync('token')
    return new Promise((resolve, reject) => {
      uni.uploadFile({
        url: `${baseUrl}/api/conversation/voice/upload`,
        filePath,
        name: 'file',
        formData: deviceId ? { device_id: deviceId } : {},
        header: token ? { Authorization: `Bearer ${token}` } : {},
        success: (res) => {
          if (res.statusCode === 200) {
            resolve(JSON.parse(res.data))
          } else {
            reject(new Error('语音上传失败'))
          }
        },
        fail: (err) => reject(new Error(err.errMsg)),
      })
    })
  },

  listConversations: (limit: number = 20) =>
    http.get<{ conversations: any[]; total: number }>('/api/conversation/history/list', {
      limit,
    }),

  getConversations: () =>
    http.get<any[]>('/api/conversations'),

  getHistory: (conversationId: string, page: number = 1, limit: number = 50) =>
    http.get('/api/conversation/history', {
      conversation_id: conversationId,
      page,
      limit,
    }),

  getActionResults: (conversationId: string, limit: number = 50) =>
    http.get<{ actions: any[]; total: number }>(`/api/conversation/history/${conversationId}/actions`, {
      limit,
    }),

  deleteConversation: (conversationId: string) =>
    http.del(`/api/conversation/history/${conversationId}`),

  exportConversation: (conversationId: string, format: 'pdf' | 'txt' = 'txt') =>
    http.post(`/api/conversations/${conversationId}/export`, { format }),
}

/**
 * 创建对话 WebSocket 连接
 * @param deviceId 设备 ID
 * @param token JWT Token
 * @param options 额外选项（onMessage、onConnect、onClose 等）
 * @returns WebSocketManager 实例（需手动调用 connect()）
 */
export function createConversationWs(
  deviceId: string,
  token: string,
  options?: {
    onMessage?: (data: any) => void
    onConnect?: () => void
    onClose?: () => void
  },
): WebSocketManager {
  const ws = new WebSocketManager({
    url: `${getWsBaseUrl()}/api/conversation/ws/${encodeURIComponent(deviceId)}?token=${encodeURIComponent(token)}`,
    onMessage: options?.onMessage,
    onConnect: options?.onConnect,
    onClose: options?.onClose,
    reconnect: true,
    pingInterval: 30000,
  })
  return ws
}
