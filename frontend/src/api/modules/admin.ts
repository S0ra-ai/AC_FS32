// Admin API — 管理后台接口
import http from '../request'

export const adminApi = {
  // Dashboard
  getDashboard: () => http.get('/api/admin/dashboard'),

  // Users
  getUsers: (params?: { search?: string; role?: string; page?: number; per_page?: number }) =>
    http.get('/api/admin/users', params),
  getUser: (id: string) => http.get(`/api/admin/users/${id}`),
  updateUser: (id: string, data: { role?: string; is_active?: boolean }) =>
    http.put(`/api/admin/users/${id}`, data),
  deleteUser: (id: string) => http.del(`/api/admin/users/${id}`),
  resetUserPassword: (id: string) => http.post(`/api/admin/users/${id}/reset-password`),

  // Teachers
  getTeachers: (params?: { search?: string }) =>
    http.get('/api/admin/teachers', params),
  createTeacher: (data: { name: string; employee_id: string; phone?: string }) =>
    http.post('/api/admin/teachers', data),
  updateTeacher: (id: string, data: { name?: string; phone?: string; status?: string }) =>
    http.put(`/api/admin/teachers/${id}`, data),
  resetTeacherPassword: (id: string) =>
    http.post(`/api/admin/teachers/${id}/reset-password`),

  // Classes
  getClasses: () => http.get('/api/admin/classes'),
  createClass: (data: { name: string; grade: number; head_teacher_id?: string }) =>
    http.post('/api/admin/classes', data),
  updateClass: (id: string, data: { name?: string; grade?: number }) =>
    http.put(`/api/admin/classes/${id}`, data),
  getClassStudents: (id: string) =>
    http.get(`/api/admin/classes/${id}/students`),
  bindClassTeacher: (id: string, teacher_id: string) =>
    http.put(`/api/admin/classes/${id}/teacher`, { teacher_id }),

  // Students
  getStudents: (params?: { search?: string; class_id?: string; status?: string }) =>
    http.get('/api/admin/students', params),
  createStudent: (data: { name: string; student_id: string; class_id?: string; parent_name?: string; parent_phone?: string }) =>
    http.post('/api/admin/students', data),
  transferStudent: (id: string, class_id: string) =>
    http.post(`/api/admin/students/${id}/transfer`, { class_id }),
  toggleBanStudent: (id: string) =>
    http.post(`/api/admin/students/${id}/toggle-ban`),

  // Exercise Types
  getExerciseTypes: () => http.get('/api/admin/exercise-types'),
  createExerciseType: (data: { name: string; unit: string; description?: string }) =>
    http.post('/api/admin/exercise-types', data),
  updateExerciseType: (id: string, data: { name?: string; unit?: string; description?: string; status?: string }) =>
    http.put(`/api/admin/exercise-types/${id}`, data),

  // Logs
  getLogs: (params?: { action_type?: string; page?: number; per_page?: number }) =>
    http.get('/api/admin/logs', params),
}
