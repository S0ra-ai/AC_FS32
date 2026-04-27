import { createMissingEndpointError } from '../request'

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

export const tasksApi = {
  // TODO(backend): expose a real autonomy inspection task endpoint, then replace this placeholder.
  startAutonomyTask(_params: AutonomyTaskStartParams): Promise<AutonomyTaskInfo> {
    return Promise.reject(createMissingEndpointError('自主巡检任务 API 尚未在后端开放，无法创建真实任务'))
  },
}

export const tasks = tasksApi
