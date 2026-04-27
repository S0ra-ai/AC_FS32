import http from '../request'

export interface MappingSessionInfo {
  session_id: string
  session_key: string
  device_id: string
  status: string
  source_mode: string
  compute_job_id: string
  compute_status: string
  robot_stream_url: string
  frontend_ws_url: string
  required_streams: string[]
  optional_streams: string[]
  stream_contract: Record<string, any>
  created_at: string
}

export interface MapMetadata {
  id: string
  name: string
  created_at: string
  size?: number
  grid_quality?: 'high' | 'medium' | 'low'
}

export const mapApi = {
  list: () =>
    http.get<any[]>('/api/maps'),

  getMaps: () =>
    http.get<MapMetadata[]>('/api/maps'),

  createSession: (deviceId: string, data: {
    source_mode?: string
    required_streams?: string[]
    optional_streams?: string[]
    trace_id?: string
  } = {}) =>
    http.post<{ success: boolean; message: string; data: MappingSessionInfo }>(
      `/api/maps/${deviceId}/sessions`,
      {
        source_mode: data.source_mode || 'real',
        required_streams: data.required_streams || ['lidar_scan', 'odometry', 'imu', 'health'],
        optional_streams: data.optional_streams || ['camera_frame', 'depth', 'detection'],
        trace_id: data.trace_id,
      },
    ),

  getSession: (sessionId: string) =>
    http.get<{ success: boolean; message: string; data: MappingSessionInfo }>(
      `/api/maps/sessions/${sessionId}`,
    ),

  stopMapping: (deviceId: string, name: string = 'default') =>
    http.post(`/api/maps/${deviceId}/stop?name=${encodeURIComponent(name)}`),

  getImage: (id: string) => {
    const baseUrl = uni.getStorageSync('api_base_url') || 'http://localhost:8000'
    return `${baseUrl}/api/maps/${id}/image`
  },

  remove: (id: string) =>
    http.del(`/api/maps/${id}`),
}
