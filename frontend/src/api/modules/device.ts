import http, { buildApiUrl, getAuthToken, unwrapEnvelope } from '../request'
import type {
  ActionCatalogResponse,
  ApiEnvelope,
  ControlApiResponse,
  Device,
  DeviceRegisterParams,
  DeviceUpdateParams,
  ProductActionCommand,
} from '../types'

export type {
  ActionCatalogResponse,
  ControlApiResponse,
  Device,
  DeviceRegisterParams,
  DeviceUpdateParams,
  ProductActionCommand,
}

interface BackendDevice {
  id?: string
  device_id?: string
  name?: string
  platform_type?: number
  platform?: number
  is_online?: boolean
  status?: string
  last_heartbeat?: string | null
  battery_percentage?: number
  battery?: number
  battery_mv?: number
  cpu_temp?: number
}

function normalizeDevice(raw: BackendDevice): Device {
  const deviceId = raw.device_id || raw.id || ''
  const platform = raw.platform ?? raw.platform_type ?? 1
  const isOnline = raw.is_online ?? raw.status === 'online'
  return {
    id: deviceId,
    device_id: deviceId,
    db_id: raw.id && raw.id !== deviceId ? raw.id : undefined,
    name: raw.name || deviceId,
    platform,
    platform_type: raw.platform_type ?? platform,
    status: raw.status || (isOnline ? 'online' : 'offline'),
    is_online: isOnline,
    last_heartbeat: raw.last_heartbeat ?? undefined,
    battery: raw.battery ?? raw.battery_percentage,
    battery_mv: raw.battery_mv,
    cpu_temp: raw.cpu_temp,
  }
}

function withNormalizedData<T>(envelope: ApiEnvelope<unknown>, data: T): ApiEnvelope<T> {
  return { ...envelope, data }
}

function toRegisterPayload(data: DeviceRegisterParams): { device_id: string; name: string; platform_type: number } {
  const deviceId = data.device_id?.trim()
  if (!deviceId) {
    throw new Error('注册设备缺少 device_id；请先在页面补充设备 ID 字段后再调用后端注册接口')
  }
  return {
    device_id: deviceId,
    name: data.name,
    platform_type: data.platform_type ?? data.platform ?? 1,
  }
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
  list: async (): Promise<ApiEnvelope<Device[]>> => {
    const result = await http.get<ApiEnvelope<BackendDevice[]>>('/api/devices')
    return withNormalizedData(result, (result.data || []).map(normalizeDevice))
  },

  get: async (id: string): Promise<ApiEnvelope<Device>> => {
    const result = await http.get<ApiEnvelope<BackendDevice>>(`/api/devices/${encodeURIComponent(id)}`)
    return withNormalizedData(result, normalizeDevice(unwrapEnvelope(result)))
  },

  register: async (data: DeviceRegisterParams): Promise<ApiEnvelope<Device>> => {
    const result = await http.post<ApiEnvelope<BackendDevice>>('/api/devices', toRegisterPayload(data))
    return withNormalizedData(result, normalizeDevice(unwrapEnvelope(result)))
  },

  update: async (id: string, data: DeviceUpdateParams): Promise<ApiEnvelope<Device>> => {
    const result = await http.put<ApiEnvelope<BackendDevice>>(`/api/devices/${encodeURIComponent(id)}`, data)
    return withNormalizedData(result, normalizeDevice(unwrapEnvelope(result)))
  },

  remove: (id: string) =>
    http.del<ApiEnvelope<null>>(`/api/devices/${encodeURIComponent(id)}`),

  listActions: () =>
    http.get<ActionCatalogResponse>('/api/control/actions'),

  sendAction: (deviceId: string, action: string, params: Record<string, unknown> = {}) =>
    http.post<ControlApiResponse>(`/api/control/${encodeURIComponent(deviceId)}/command`, { action, params }),

  sendCommand: (deviceId: string, command: ProductActionCommand) =>
    http.post<ControlApiResponse>(`/api/control/${encodeURIComponent(deviceId)}/command`, command),

  sendDriveCommand: (deviceId: string, direction: string, speed: number) => {
    const action = driveDirectionToAction(direction)
    const params = action === 'move.stop' ? { emergency: false } : { speed, duration: 0 }
    return deviceApi.sendAction(deviceId, action, params)
  },

  stopMovement: (deviceId: string, emergency = false) =>
    deviceApi.sendAction(deviceId, 'move.stop', { emergency }),

  setLed: (deviceId: string, on: boolean, blink = false) =>
    deviceApi.sendAction(deviceId, 'peripheral.led', { on, blink }),

  setRgb: (deviceId: string, r: number, g: number, b: number) =>
    deviceApi.sendAction(deviceId, 'peripheral.rgb', { colors: [[0, r, g, b]] }),

  startMapping: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'mapping.start'),

  stopMapping: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'mapping.stop'),

  calibrateImu: (deviceId: string) =>
    deviceApi.sendAction(deviceId, 'calibration.imu', { type: 'imu' }),

  getCameraStreamUrl: (deviceId: string): string => {
    const token = getAuthToken()
    return `${buildApiUrl(`/api/streams/${encodeURIComponent(deviceId)}/camera.mjpg`)}?token=${encodeURIComponent(token)}`
  },

  getDeviceDetail: async (deviceId: string): Promise<Device> => {
    const result = await deviceApi.get(deviceId)
    return unwrapEnvelope(result)
  },

  getSharedUsers: async (deviceId: string): Promise<Array<{ id: string; username: string; email: string; permission: string }>> => {
    const result = await http.get<ApiEnvelope<Array<{ id: string; username: string; email: string; permission: string }>>>(`/api/devices/${encodeURIComponent(deviceId)}/shared-users`)
    return unwrapEnvelope(result)
  },

  removeSharedUser: async (deviceId: string, userId: string): Promise<void> => {
    await http.del<ApiEnvelope<null>>(`/api/devices/${encodeURIComponent(deviceId)}/shared-users/${encodeURIComponent(userId)}`)
  },

  updateDevicePermissions: async (deviceId: string, data: { permissions: string[] }): Promise<void> => {
    await http.post<ApiEnvelope<null>>(`/api/devices/${encodeURIComponent(deviceId)}/permissions`, data)
  },
}

export const devices = deviceApi
