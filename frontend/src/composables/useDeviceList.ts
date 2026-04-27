import { computed } from 'vue'
import { useDevicesStore, type DeviceGroupMode } from '@/store'

export function useDeviceList() {
  const store = useDevicesStore()

  return {
    devices: computed(() => store.devices),
    filteredDevices: computed(() => store.filteredDevices),
    groupedDevices: computed(() => store.groupedDevices),
    loading: computed(() => store.loading),
    searchQuery: computed(() => store.searchQuery),
    groupBy: computed(() => store.groupBy),
    fetchDevices: store.fetchDevices,
    deleteDevice: store.removeDevice,
    setSearchQuery: store.setSearchQuery,
    setGroupBy: (type: DeviceGroupMode) => store.setGroupBy(type),
  }
}
