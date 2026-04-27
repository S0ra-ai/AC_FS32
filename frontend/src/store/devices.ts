import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { deviceApi, type ControlApiResponse, type Device, type ProductActionCommand } from '@/api/modules/device'
import { useNotificationsStore } from './notifications'

export type DeviceStatus = 'online' | 'offline' | 'unknown' | string
export type DeviceGroupMode = 'status' | 'type'

function unwrapData<T>(value: T | { data: T }): T {
  if (value && typeof value === 'object' && 'data' in value) {
    return (value as { data: T }).data
  }
  return value as T
}

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}

export const useDevicesStore = defineStore('devices', () => {
  const devices = ref<Device[]>([])
  const currentDeviceId = ref<string>('')
  const loading = ref(false)
  const controlPending = ref(false)
  const error = ref<string | null>(null)
  const searchQuery = ref('')
  const groupBy = ref<DeviceGroupMode>('status')
  const lastLoadedAt = ref(0)

  const currentDevice = computed(() => devices.value.find(device => device.id === currentDeviceId.value) ?? null)
  const onlineDevices = computed(() => devices.value.filter(device => device.status === 'online'))
  const offlineDevices = computed(() => devices.value.filter(device => device.status !== 'online'))
  const hasDevices = computed(() => devices.value.length > 0)
  const canControlCurrentDevice = computed(() => currentDevice.value?.status === 'online')

  const filteredDevices = computed(() => {
    const query = searchQuery.value.trim().toLowerCase()
    if (!query) return devices.value
    return devices.value.filter(device =>
      device.name.toLowerCase().includes(query) || device.id.toLowerCase().includes(query),
    )
  })

  const groupedDevices = computed(() => {
    const groups: Record<string, Device[]> = {}
    if (groupBy.value === 'status') {
      groups.online = filteredDevices.value.filter(device => device.status === 'online')
      groups.offline = filteredDevices.value.filter(device => device.status !== 'online')
      return groups
    }
    const platformLabels: Record<number, string> = { 0: 'test', 1: 'car' }
    filteredDevices.value.forEach(device => {
      const key = platformLabels[device.platform] || 'unknown'
      if (!groups[key]) groups[key] = []
      groups[key].push(device)
    })
    return groups
  })

  function upsertDevice(device: Device): void {
    const index = devices.value.findIndex(next => next.id === device.id)
    if (index >= 0) {
      devices.value[index] = { ...devices.value[index], ...device }
    } else {
      devices.value.push(device)
    }
  }

  function setCurrentDevice(id: string): void {
    currentDeviceId.value = id
  }

  function setSearchQuery(query: string): void {
    searchQuery.value = query
  }

  function setGroupBy(mode: DeviceGroupMode): void {
    groupBy.value = mode
  }

  async function fetchDevices(): Promise<Device[]> {
    loading.value = true
    error.value = null
    try {
      const result = await deviceApi.list()
      const list = unwrapData<Device[]>(result) ?? []
      devices.value = list
      lastLoadedAt.value = Date.now()
      if (!currentDeviceId.value && list.length > 0) currentDeviceId.value = list[0].id
      return list
    } catch (err) {
      const message = getErrorMessage(err, '加载设备列表失败')
      error.value = message
      useNotificationsStore().push({ title: '设备列表加载失败', message, severity: 'error' })
      throw err
    } finally {
      loading.value = false
    }
  }

  async function fetchDevice(id: string): Promise<Device | null> {
    loading.value = true
    error.value = null
    try {
      const result = await deviceApi.get(id)
      const device = unwrapData<Device>(result)
      if (device) {
        upsertDevice(device)
        currentDeviceId.value = device.id
      }
      return device ?? null
    } catch (err) {
      const message = getErrorMessage(err, '加载设备详情失败')
      error.value = message
      useNotificationsStore().push({ title: '设备详情加载失败', message, severity: 'error' })
      throw err
    } finally {
      loading.value = false
    }
  }

  async function registerDevice(data: { name: string; platform: number }): Promise<Device> {
    const result = await deviceApi.register(data)
    const device = unwrapData<Device>(result)
    upsertDevice(device)
    currentDeviceId.value = device.id
    useNotificationsStore().push({ title: '设备注册成功', message: device.name, severity: 'success' })
    return device
  }

  async function removeDevice(id: string): Promise<void> {
    await deviceApi.remove(id)
    devices.value = devices.value.filter(device => device.id !== id)
    if (currentDeviceId.value === id) currentDeviceId.value = devices.value[0]?.id || ''
  }

  async function sendAction(deviceId: string, action: string, params: Record<string, unknown> = {}): Promise<ControlApiResponse> {
    controlPending.value = true
    try {
      return await deviceApi.sendAction(deviceId, action, params)
    } catch (err) {
      const message = getErrorMessage(err, '设备指令发送失败')
      useNotificationsStore().push({ title: '设备控制失败', message, severity: 'error' })
      throw err
    } finally {
      controlPending.value = false
    }
  }

  async function sendCommand(deviceId: string, command: ProductActionCommand): Promise<ControlApiResponse> {
    controlPending.value = true
    try {
      return await deviceApi.sendCommand(deviceId, command)
    } catch (err) {
      const message = getErrorMessage(err, '设备命令发送失败')
      useNotificationsStore().push({ title: '设备命令失败', message, severity: 'error' })
      throw err
    } finally {
      controlPending.value = false
    }
  }

  return {
    devices,
    currentDeviceId,
    loading,
    controlPending,
    error,
    searchQuery,
    groupBy,
    lastLoadedAt,
    currentDevice,
    onlineDevices,
    offlineDevices,
    hasDevices,
    canControlCurrentDevice,
    filteredDevices,
    groupedDevices,
    upsertDevice,
    setCurrentDevice,
    setSearchQuery,
    setGroupBy,
    fetchDevices,
    fetchDevice,
    registerDevice,
    removeDevice,
    sendAction,
    sendCommand,
  }
})
