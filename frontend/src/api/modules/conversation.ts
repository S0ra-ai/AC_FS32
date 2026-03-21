import http from '../request'

export const conversationApi = {
  chat: (data: { message: string; device_id?: string; user_id?: string; conversation_id?: string }) =>
    http.post<{ reply: string; conversation_id: string; actions?: any[] }>('/api/conversation/chat', data),

  uploadVoice: (filePath: string, deviceId?: string) => {
    const baseUrl = uni.getStorageSync('api_base_url') || 'http://localhost:9090'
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

  listConversations: (userId: string, limit: number = 20) =>
    http.get<{ conversations: any[]; total: number }>('/api/conversation/history/list', {
      user_id: userId,
      limit,
    }),

  getHistory: (conversationId: string, userId?: string, page: number = 1, limit: number = 50) =>
    http.get('/api/conversation/history', {
      conversation_id: conversationId,
      user_id: userId,
      page,
      limit,
    }),

  deleteConversation: (conversationId: string, userId?: string) =>
    http.del(`/api/conversation/history/${conversationId}`, {
      user_id: userId,
    }),
}
