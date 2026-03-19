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
    instance.post(`/devices/${deviceId}/command`, command),

  // 系统
  getSystemStatus: () => instance.get('/system/status'),
  getSystemConfig: () => instance.get('/system/config'),
  updateSystemConfig: (data) => instance.put('/system/config', data),
}

export default instance
