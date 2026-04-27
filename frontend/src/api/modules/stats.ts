import http from '../request'

export interface UserStats {
  week_exercise_time: number
  badge_count: number
  completion_rate: number
  week_sessions: number
  last_exercise?: string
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

export const statsApi = {
  // 获取用户统计数据
  getUserStats: () =>
    http.get<any>('/api/user/stats'),

  // 获取本周运动记录
  getWeekExercise: () =>
    http.get<ExerciseRecord[]>('/api/user/exercise/week'),

  // 获取运动模式分布
  getExerciseTypes: () =>
    http.get<ChartData[]>('/api/user/exercise/types'),

  // 获取热量消耗数据
  getCalorieStats: () =>
    http.get<{ target: number; actual: number }>('/api/user/calories'),

  // 获取设备状态
  getDeviceStatus: () =>
    http.get<any>('/api/devices/status'),
}
