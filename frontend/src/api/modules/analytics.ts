import http from '../request'
import type { ApiEnvelope, TelemetryRecord, TelemetrySummary } from '../types'

export type { TelemetryRecord, TelemetrySummary }

export interface UserStats {
  week_exercise_time?: number
  badge_count?: number
  completion_rate?: number
  week_sessions?: number
  last_exercise?: string
  this_week_exercise_time?: number
  this_week_exercise_count?: number
  total_medals?: number
  this_week_sessions?: Array<Record<string, unknown>>
}

export interface ChartData {
  name: string
  value: number
}

export interface ExerciseRecord {
  date: string
  duration: number
  type: string
  calories?: number
}

export const analyticsApi = {
  queryTelemetry: (params: { device_id: string; start_time?: string; end_time?: string; limit?: number }) =>
    http.get<ApiEnvelope<TelemetryRecord[]>>('/api/analytics/telemetry', params),

  getSummary: (deviceId: string) =>
    http.get<ApiEnvelope<TelemetrySummary>>(`/api/analytics/summary/${encodeURIComponent(deviceId)}`),

  cleanupTelemetry: (days = 30) =>
    http.del<ApiEnvelope<{ deleted: number }>>('/api/analytics/cleanup', { days }),

  getUserStats: () =>
    http.get<ApiEnvelope<UserStats>>('/api/user/stats'),

  getWeekExercise: () =>
    http.get<ApiEnvelope<ExerciseRecord[]>>('/api/user/exercise/week'),

  getExerciseTypes: () =>
    http.get<ApiEnvelope<ChartData[]>>('/api/user/exercise/types'),

  getCalorieStats: () =>
    http.get<ApiEnvelope<{ target: number; actual: number }>>('/api/user/calories'),

  getDeviceStatus: () =>
    http.get<ApiEnvelope<unknown>>('/api/devices/status'),
}

export const analytics = analyticsApi
export const statsApi = analyticsApi
