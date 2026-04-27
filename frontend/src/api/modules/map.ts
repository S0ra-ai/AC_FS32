import http from '../request'
import type { ApiEnvelope, MapMetadata, MappingSessionInfo } from '../types'

export type { MapMetadata, MappingSessionInfo }

export interface MappingSessionCreateParams {
  source_mode?: string
  required_streams?: string[]
  optional_streams?: string[]
  trace_id?: string
}

export const mapApi = {
  list: () => http.get<ApiEnvelope<MapMetadata[]>>('/api/maps'),

  getMaps: () => http.get<ApiEnvelope<MapMetadata[]>>('/api/maps'),

  createSession: (deviceId: string, data: MappingSessionCreateParams = {}) =>
    http.post<ApiEnvelope<MappingSessionInfo>>(
      `/api/maps/${encodeURIComponent(deviceId)}/sessions`,
      {
        source_mode: data.source_mode || 'real',
        required_streams: data.required_streams || ['lidar_scan', 'odometry', 'imu', 'health'],
        optional_streams: data.optional_streams || ['camera_frame', 'depth', 'detection'],
        trace_id: data.trace_id,
      },
    ),

  getSession: (sessionId: string) =>
    http.get<ApiEnvelope<MappingSessionInfo>>(`/api/maps/sessions/${encodeURIComponent(sessionId)}`),

  stopMapping: (deviceId: string, name = 'default') =>
    http.post<ApiEnvelope<unknown>>(`/api/maps/${encodeURIComponent(deviceId)}/stop?name=${encodeURIComponent(name)}`),

  getImage: (id: string) =>
    `${uni.getStorageSync('api_base_url') || 'http://localhost:8000'}/api/maps/${encodeURIComponent(id)}/image`,

  remove: (id: string) =>
    http.del<ApiEnvelope<null>>(`/api/maps/${encodeURIComponent(id)}`),
}

export const maps = mapApi
