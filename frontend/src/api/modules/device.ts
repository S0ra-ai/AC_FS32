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

export const deviceApi = {
  list: () =>
    http.get<Device[]>('/api/devices'),

  get: (id: string) =>
    http.get<Device>(`/api/devices/${id}`),

  register: (data: { name: string; platform: number }) =>
    http.post<Device>('/api/devices', data),

  update: (id: string, data: Partial<Device>) =>
    http.put<Device>(`/api/devices/${id}`, data),

  remove: (id: string) =>
    http.del(`/api/devices/${id}`),

  sendCommand: (deviceId: string, command: any) =>
    http.post(`/api/control/${deviceId}/command`, command),
}
