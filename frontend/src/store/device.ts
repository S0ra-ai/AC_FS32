import { defineStore } from 'pinia'
import { ref } from 'vue'
import { deviceApi, type Device } from '@/api/modules/device'

export const useDeviceStore = defineStore('device', () => {
  const devices = ref<Device[]>([])
  const currentDevice = ref<Device | null>(null)
  const loading = ref(false)

  async function fetchDevices() {
    loading.value = true
    try {
      const res = await deviceApi.list()
      devices.value = res?.data ?? res ?? []
    } catch (e) {
      console.error('[DeviceStore] fetchDevices failed:', e)
    } finally {
      loading.value = false
    }
  }

  async function fetchDevice(id: string) {
    loading.value = true
    try {
      const res = await deviceApi.get(id)
      currentDevice.value = res?.data ?? res ?? null
    } catch (e) {
      console.error('[DeviceStore] fetchDevice failed:', e)
    } finally {
      loading.value = false
    }
  }

  async function registerDevice(data: { name: string; platform: number }) {
    const res = await deviceApi.register(data)
    const device = res?.data ?? res
    devices.value.push(device)
    return device
  }

  async function removeDevice(id: string) {
    await deviceApi.remove(id)
    devices.value = devices.value.filter((d) => d.id !== id)
  }

  return {
    devices,
    currentDevice,
    loading,
    fetchDevices,
    fetchDevice,
    registerDevice,
    removeDevice,
  }
})
