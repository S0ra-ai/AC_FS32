import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { deviceApi } from '@/api/modules/device'
import { mapApi, type MapMetadata, type MappingSessionInfo } from '@/api/modules/map'
import { useNotificationsStore } from './notifications'

export type TaskKind = 'mapping' | 'build' | 'autonomy'
export type TaskStatus = 'idle' | 'queued' | 'running' | 'succeeded' | 'failed' | 'aborted'

export interface ZhiXunTask {
  id: string
  kind: TaskKind
  title: string
  deviceId?: string
  status: TaskStatus
  progress: number
  createdAt: number
  updatedAt: number
  metadata?: Record<string, unknown>
}

function unwrapData<T>(value: T | { data: T }): T {
  if (value && typeof value === 'object' && 'data' in value) return (value as { data: T }).data
  return value as T
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

export const useTasksStore = defineStore('tasks', () => {
  const tasks = ref<ZhiXunTask[]>([])
  const maps = ref<MapMetadata[]>([])
  const activeJobs = ref<Record<string, ZhiXunTask>>({})
  const loading = ref(false)
  const error = ref<string | null>(null)

  const runningTasks = computed(() => tasks.value.filter(task => task.status === 'running' || task.status === 'queued'))
  const mappingTasks = computed(() => tasks.value.filter(task => task.kind === 'mapping'))
  const autonomyTasks = computed(() => tasks.value.filter(task => task.kind === 'autonomy'))
  const buildTasks = computed(() => tasks.value.filter(task => task.kind === 'build'))
  const overallProgress = computed(() => {
    if (runningTasks.value.length === 0) return 0
    return Math.round(runningTasks.value.reduce((sum, task) => sum + task.progress, 0) / runningTasks.value.length)
  })

  function upsertTask(task: ZhiXunTask): void {
    const now = Date.now()
    const next = { ...task, updatedAt: now }
    const index = tasks.value.findIndex(item => item.id === task.id)
    if (index >= 0) tasks.value[index] = { ...tasks.value[index], ...next }
    else tasks.value.unshift(next)
    if (next.status === 'running' || next.status === 'queued') activeJobs.value[next.id] = next
    else delete activeJobs.value[next.id]
  }

  function setTaskProgress(id: string, progress: number, status?: TaskStatus): void {
    const task = tasks.value.find(item => item.id === id)
    if (!task) return
    upsertTask({ ...task, progress: Math.max(0, Math.min(100, progress)), status: status || task.status })
  }

  async function fetchMaps(): Promise<MapMetadata[]> {
    loading.value = true
    error.value = null
    try {
      const result = await mapApi.getMaps()
      maps.value = unwrapData<MapMetadata[]>(result) ?? []
      return maps.value
    } catch (err) {
      const message = getErrorMessage(err, '加载地图列表失败')
      error.value = message
      useNotificationsStore().push({ title: '地图加载失败', message, severity: 'error' })
      throw err
    } finally {
      loading.value = false
    }
  }

  async function startMapping(deviceId: string, options: { sourceMode?: string; traceId?: string } = {}): Promise<ZhiXunTask> {
    loading.value = true
    error.value = null
    try {
      const result = await mapApi.createSession(deviceId, {
        source_mode: options.sourceMode || 'real',
        trace_id: options.traceId,
      })
      const session = unwrapData<MappingSessionInfo>(result)
      const task: ZhiXunTask = {
        id: session.compute_job_id || session.session_id,
        kind: 'mapping',
        title: `建图任务 ${session.session_key || session.session_id}`,
        deviceId,
        status: session.compute_status === 'running' ? 'running' : 'queued',
        progress: 0,
        createdAt: Date.now(),
        updatedAt: Date.now(),
        metadata: { session },
      }
      upsertTask(task)
      return task
    } catch (err) {
      const message = getErrorMessage(err, '启动建图任务失败')
      error.value = message
      useNotificationsStore().push({ title: '建图启动失败', message, severity: 'error' })
      throw err
    } finally {
      loading.value = false
    }
  }

  async function stopMapping(deviceId: string, mapName = 'default'): Promise<void> {
    await mapApi.stopMapping(deviceId, mapName)
    Object.values(activeJobs.value)
      .filter(task => task.kind === 'mapping' && task.deviceId === deviceId)
      .forEach(task => setTaskProgress(task.id, task.progress, 'aborted'))
  }

  async function startBuildTask(deviceId: string): Promise<ZhiXunTask> {
    const result = await deviceApi.startMapping(deviceId)
    const task: ZhiXunTask = {
      id: `build-${deviceId}-${Date.now()}`,
      kind: 'build',
      title: '构建/建图控制任务',
      deviceId,
      status: 'running',
      progress: 0,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      metadata: { result },
    }
    upsertTask(task)
    return task
  }

  function registerAutonomyTask(deviceId: string, title = '自主巡检任务'): ZhiXunTask {
    const task: ZhiXunTask = {
      id: `autonomy-${deviceId}-${Date.now()}`,
      kind: 'autonomy',
      title,
      deviceId,
      status: 'queued',
      progress: 0,
      createdAt: Date.now(),
      updatedAt: Date.now(),
      metadata: { backendGap: 'TODO: 对接自主巡检任务 API 后替换本地占位任务。' },
    }
    upsertTask(task)
    return task
  }

  function clearFinished(): void {
    tasks.value = tasks.value.filter(task => task.status === 'running' || task.status === 'queued')
  }

  return {
    tasks,
    maps,
    activeJobs,
    loading,
    error,
    runningTasks,
    mappingTasks,
    autonomyTasks,
    buildTasks,
    overallProgress,
    upsertTask,
    setTaskProgress,
    fetchMaps,
    startMapping,
    stopMapping,
    startBuildTask,
    registerAutonomyTask,
    clearFinished,
  }
})
