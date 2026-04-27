import { ref, computed } from 'vue'
import type { Device } from '@/api/modules/device'
import { deviceApi } from '@/api/modules/device'

export function useDeviceList() {
  const devices = ref<Device[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  const groupBy = ref<'status' | 'type'>('status')

  const filteredDevices = computed(() => {
    let result = devices.value
    
    if (searchQuery.value.trim()) {
      const query = searchQuery.value.toLowerCase()
      result = result.filter(
        d => d.name.toLowerCase().includes(query) || d.id.toLowerCase().includes(query)
      )
    }
    
    return result
  })

  const groupedDevices = computed(() => {
    const result: Record<string, Device[]> = {}
    
    if (groupBy.value === 'status') {
      result['online'] = filteredDevices.value.filter(d => d.status === 'online')
      result['offline'] = filteredDevices.value.filter(d => d.status === 'offline')
    } else {
      const platforms: Record<number, string> = { 0: 'test', 1: 'car', 2: 'dog' }
      filteredDevices.value.forEach(d => {
        const key = platforms[d.platform] || 'unknown'
        if (!result[key]) result[key] = []
        result[key].push(d)
      })
    }
    
    return result
  })

  async function fetchDevices() {
    loading.value = true
    try {
      const res = await deviceApi.list()
      devices.value = res?.data ?? res ?? []
    } catch (e) {
      console.error('[useDeviceList] fetchDevices failed:', e)
    } finally {
      loading.value = false
    }
  }

  async function deleteDevice(id: string) {
    await deviceApi.remove(id)
    devices.value = devices.value.filter(d => d.id !== id)
  }

  function setSearchQuery(query: string) {
    searchQuery.value = query
  }

  function setGroupBy(type: 'status' | 'type') {
    groupBy.value = type
  }

  return {
    devices,
    filteredDevices,
    groupedDevices,
    loading,
    searchQuery,
    groupBy,
    fetchDevices,
    deleteDevice,
    setSearchQuery,
    setGroupBy,
  }
}
