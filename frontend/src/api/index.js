import axios from 'axios'

const instance = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

instance.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

instance.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export const api = {
  // 认证
  login: (username, password) =>
    instance.post('/auth/login', { username, password }),
  register: (data) => instance.post('/auth/register', data),
  refreshToken: () => instance.post('/auth/refresh'),

  // 设备
  getDevices: () => instance.get('/devices'),
  getDevice: (id) => instance.get(`/devices/${id}`),
  registerDevice: (data) => instance.post('/devices', data),
  updateDevice: (id, data) => instance.put(`/devices/${id}`, data),
  deleteDevice: (id) => instance.delete(`/devices/${id}`),

  // 控制指令
  sendCommand: (deviceId, command) =>
    instance.post(`/control/${deviceId}/command`, command),

  // 系统
  getSystemStatus: () => instance.get('/system/status'),
  getSystemConfig: () => instance.get('/system/config'),
  updateSystemConfig: (data) => instance.put('/system/config', data),

  // 对话
  chat: (payload) => instance.post('/conversation/chat', payload),
  voiceUpload: (formData) =>
    instance.post('/conversation/voice/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 30000,
    }),
  getConversationHistory: (params) =>
    instance.get('/conversation/history', { params }),
  deleteConversationHistory: (sessionId) =>
    instance.delete(`/conversation/history/${sessionId}`),

  // 地图
  getMaps: () => instance.get('/maps'),
  getMapImage: (id) => `/api/maps/${id}/image`,
  deleteMap: (id) => instance.delete(`/maps/${id}`),

  // 健身
  getExerciseSessions: (params) =>
    instance.get('/fitness/sessions', { params }),
  getExerciseStats: (deviceId) =>
    instance.get(`/fitness/stats/${deviceId}`),
  getLeaderboard: (params) =>
    instance.get('/fitness/leaderboard', { params }),
  createExerciseSession: (data) =>
    instance.post('/fitness/sessions', data),
}

export default instance
