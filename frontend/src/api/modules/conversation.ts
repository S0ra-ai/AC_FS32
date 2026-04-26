import http from '../request'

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
}
