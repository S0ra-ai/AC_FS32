import { createMissingEndpointError, request } from '../request'
import type { ApiResponse } from '../types'

export interface AutonomyTaskStartParams {
  deviceId: string
  mapId?: string
  routeId?: string
  title?: string
}

export interface AutonomyTaskInfo {
  id: string
  deviceId: string
  status: string
  progress: number
}

export interface Task {
  id: string
  title: string
  description: string
  status: 'pending' | 'scheduled' | 'running' | 'completed' | 'failed' | 'cancelled'
  priority: 'low' | 'normal' | 'high' | 'urgent'
  estimated_duration: number
  parameters?: Record<string, any>
  created_at: string
  scheduled_at?: string
  started_at?: string
  completed_at?: string
  result_data?: any
  error?: string
}

export interface TaskLog {
  id: string
  level: 'debug' | 'info' | 'warn' | 'error'
  message: string
  timestamp: string
}

export const tasksApi = {
  // TODO(backend): expose a real autonomy inspection task endpoint, then replace this placeholder.
  startAutonomyTask(_params: AutonomyTaskStartParams): Promise<AutonomyTaskInfo> {
    return Promise.reject(createMissingEndpointError('自主巡检任务 API 尚未在后端开放，无法创建真实任务'))
  },

  async getTaskDetail(taskId: string): Promise<Task> {
    const res = await request.get<ApiResponse<Task>>(`/api/tasks/${taskId}`)
    return res.data
  },

  async getTaskLogs(taskId: string): Promise<TaskLog[]> {
    const res = await request.get<ApiResponse<TaskLog[]>>(`/api/tasks/${taskId}/logs`)
    return res.data
  },

  async executeTask(taskId: string): Promise<void> {
    await request.post(`/api/tasks/${taskId}/execute`)
  },

  async cancelTask(taskId: string): Promise<void> {
    await request.post(`/api/tasks/${taskId}/cancel`)
  },

  async deleteTask(taskId: string): Promise<void> {
    await request.delete(`/api/tasks/${taskId}`)
  },
}

export const tasks = tasksApi
