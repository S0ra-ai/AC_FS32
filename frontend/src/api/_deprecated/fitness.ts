import http from '../request'

export interface FitnessSession {
  id: string
  exercise_type: string
  count: number
  duration: number
  score?: number
  created_at: string
}

export interface FitnessStats {
  total_sessions: number
  total_reps: number
  best_score: number
  avg_score: number
}

export interface ExerciseTypeItem {
  id: string
  name: string
  unit: string
  description?: string
}

export const fitnessApi = {
  getSessions: (params?: { page?: number; limit?: number }) =>
    http.get('/api/fitness/sessions', params).then((r: any) => {
      const data = r?.data ?? r
      return { sessions: Array.isArray(data) ? data : [], total: Array.isArray(data) ? data.length : 0 }
    }),

  createSession: (data: { exercise_type: string; device_id?: string }) =>
    http.post<FitnessSession>('/api/fitness/sessions', data).then((r: any) => r?.data ?? r),

  getStats: (deviceId?: string) => {
    const url = deviceId && deviceId !== 'all' ? `/api/fitness/stats/${deviceId}` : '/api/fitness/stats'
    return http.get<FitnessStats>(url).then((r: any) => r?.data ?? r)
  },

  getLeaderboard: (exerciseType?: string) =>
    http.get('/api/fitness/leaderboard', { exercise_type: exerciseType }).then((r: any) => r?.data ?? r),

  getExerciseTypes: () =>
    http.get<ExerciseTypeItem[]>('/api/fitness/exercise-types').then((r: any) => r?.data ?? r),
}
