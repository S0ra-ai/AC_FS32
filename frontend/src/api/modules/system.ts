import http from '../request'
import type { ApiEnvelope, HalDeviceInfo, ModuleInfo, PerformanceInfo, SystemStatus } from '../types'

export type { HalDeviceInfo, ModuleInfo, PerformanceInfo, SystemStatus }

export interface SystemConfig {
  mqtt?: { host?: string; broker?: string; port?: number; connected?: boolean }
  llm?: { provider?: string; model?: string; api_url?: string }
  users?: Array<Record<string, unknown>>
}

export interface ShutdownRequest {
  graceful?: boolean
  timeout?: number
}

export const systemApi = {
  getStatus: () => http.get<SystemStatus>('/api/system/status'),
  getPerformance: () => http.get<ApiEnvelope<PerformanceInfo>>('/api/system/performance'),
  getModules: () => http.get<ApiEnvelope<ModuleInfo[]>>('/api/system/modules'),
  getConfig: () => http.get<SystemConfig>('/api/system/config'),
  updateConfig: (data: Partial<SystemConfig>) => http.put<ApiEnvelope<null>>('/api/system/config', data),
  getHal: () => http.get<ApiEnvelope<HalDeviceInfo[]>>('/api/system/hal'),
  shutdown: (data?: ShutdownRequest) => http.post<ApiEnvelope<null>>('/api/system/shutdown', data),
}

export const system = systemApi
