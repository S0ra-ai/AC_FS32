import http from '../request'

export interface Device {
  id: string
  name: string
  platform: number
  status: string
  last_heartbeat?: string
  battery?: number
  cpu_temp?: number
}

export interface BackendDataResponse<T> {
  data: T
}

export type ActionStatus = 'accepted' | 'rejected' | 'failed' | 'succeeded' | 'running' | 'timeout' | 'aborted'

export interface ControlApiResponse {
  success: boolean
  message: string
  data?: {
    success: boolean
    message: string
    command_id?: string
  }
}

export interface ActionCatalogResponse {
  success: boolean
  message: string
  data: {
    registry_version: string
    actions: Array<Record<string, any>>
  }
}

export interface ProductActionCommand {
  action: string
  params?: Record<string, any>
}

function driveDirectionToAction(direction: string): string {
  const map: Record<string, string> = {
    forward: 'move.forward',
    backward: 'move.backward',
    left: 'move.turn_left',
    right: 'move.turn_right',
    stop: 'move.stop',
  }
  return map[direction] || 'move.stop'
}

export const deviceApi = {
  list: () =>
    http.get<any>('/api/devices'),

  get: (id: string) =>
    http.get<any>(`/api/devices/${id}`),

  register: (data: { name: string; platform: number }) =>
    http.post<any>('/api/devices', data),

  update: (id: string, data: Partial<Device>) =>
    http.put<any>(`/api/devices/${id}`, data),

  remove: (id: string) =>
    http.del(`/api/devices/${id}`),

  listActions: () =>
    http.get<ActionCatalogResponse>('/api/control/actions'),

  sendAction: (deviceId: string, action: string, params: Record<string, any> = {}) =>
    http.post<ControlApiResponse>(`/api/control/${deviceId}/command`, { action, params }),

  sendCommand: (deviceId: string, command: ProductActionCommand) =>
    http.post<ControlApiResponse>(`/api/control/${deviceId}/command`, command),

  sendDriveCommand: (deviceId: string, direction: string, speed: number) => {
    const action = driveDirectionToAction(direction)
    const params = action === 'move.stop' ? { emergency: false } : { speed, duration: 0 }
    return deviceApi.sendAction(deviceId, action, params)
  },

  stopMovement: (deviceId: string, emergency: boolean = false) =>
    deviceApi.sendAction(deviceId, 'move.stop', { emergency }),

  setLed: (deviceId: string, on: boolean, blink: boolean = false) =>
    deviceApi.sendAction(deviceId, 'peripheral.led', { on, blink }),

  setRgb: (deviceId: string, r: number, g: number, b: number) =>
    deviceApi.sendAction(deviceId, 'peripheral.rgb', { colors: [[0, r, g, b]] }),

  startMapping: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'mapping.start'),

  stopMapping: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'mapping.stop'),

  calibrateImu: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'calibration.imu', { type: 'imu' }),

  /**
   * 获取 MJPEG 摄像头流 URL
   * 返回带 token query parameter 的完整 URL，供 <img> 标签直接加载
   */
  getCameraStreamUrl: (deviceId: string): string => {
    const baseUrl = uni.getStorageSync('api_base_url') || 'http://localhost:8000'
    const token = uni.getStorageSync('token') || ''
    return `${baseUrl}/api/streams/${deviceId}/camera.mjpg?token=${encodeURIComponent(token)}`
  },
}
