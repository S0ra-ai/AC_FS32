import { defineStore } from 'pinia'
import { api } from '@/api'

export const useDeviceStore = defineStore('device', {
  state: () => ({
    devices: [],
    currentDevice: null,
    loading: false,
  }),

  actions: {
    async fetchDevices() {
      this.loading = true
      try {
        const res = await api.getDevices()
        this.devices = res.data
      } finally {
        this.loading = false
      }
    },

    async fetchDevice(id) {
      this.loading = true
      try {
        const res = await api.getDevice(id)
        this.currentDevice = res.data
      } finally {
        this.loading = false
      }
    },

    async registerDevice(data) {
      const res = await api.registerDevice(data)
      this.devices.push(res.data)
      return res.data
    },
  },
})
