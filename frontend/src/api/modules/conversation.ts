import http from '../request'

export const conversationApi = {
  chat: (data: { message: string; device_id?: string }) =>
    http.post<{ reply: string; actions?: any[] }>('/api/conversation/chat', data),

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

  getHistory: (params?: { page?: number; limit?: number }) =>
    http.get('/api/conversation/history', params),

  deleteSession: (sessionId: string) =>
    http.del(`/api/conversation/history/${sessionId}`),
}
