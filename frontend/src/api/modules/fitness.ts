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

export const fitnessApi = {
  getSessions: (params?: { page?: number; limit?: number }) =>
    http.get<{ sessions: FitnessSession[]; total: number }>('/api/fitness/sessions', params),

  createSession: (data: { exercise_type: string; device_id?: string }) =>
    http.post<FitnessSession>('/api/fitness/sessions', data),

  getStats: (deviceId: string) =>
    http.get<FitnessStats>(`/api/fitness/stats/${deviceId}`),

  getLeaderboard: (exerciseType?: string) =>
    http.get('/api/fitness/leaderboard', { exercise_type: exerciseType }),
}
