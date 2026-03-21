// Teacher API — 教师端接口
import http from '../request'

export const teacherApi = {
  getStudents: () => http.get('/api/teacher/students'),
  getExerciseTypes: () => http.get('/api/teacher/exercise-types'),
  createTask: (data: { title: string; student_id?: string; device_id?: string; exercise_type: string; target_count: number; unit?: string; weight?: number; deadline?: string }) =>
    http.post('/api/teacher/tasks', data),
  getTasks: (params?: { status?: string }) =>
    http.get('/api/teacher/tasks', params),
  getStats: () => http.get('/api/teacher/stats'),
}
