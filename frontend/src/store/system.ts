import { defineStore } from 'pinia'
import { ref } from 'vue'
import { systemApi } from '@/api'
import { createMonitorWs, type WebSocketManager } from '@/utils/websocket'
import { getErrorMessage } from '@/utils/error'
import { useNotificationsStore } from './notifications'

export const useSystemStore = defineStore('system', () => {
  const connected = ref(false)
  const performance = ref<any>({})
  const modules = ref<any[]>([])
  const halDevices = ref<any>({})
  const lastUpdate = ref(0)
  const error = ref<string | null>(null)

  let ws: WebSocketManager | null = null

  /** 初始化：拉取数据 + 建立 WebSocket */
  async function init() {
    await fetchAll()
    connectWs()
  }

  async function fetchAll() {
    try {
      const [perfRes, modsRes, halRes] = await Promise.all([
        systemApi.getPerformance(),
        systemApi.getModules(),
        systemApi.getHal(),
      ])
      performance.value = perfRes.data ?? {}
      modules.value = modsRes.data ?? []
      halDevices.value = halRes.data ?? {}
      connected.value = true
      lastUpdate.value = Date.now()
    } catch (err) {
      connected.value = false
      error.value = getErrorMessage(err, '系统状态加载失败')
      useNotificationsStore().push({ title: '系统状态加载失败', message: error.value, severity: 'error' })
      console.warn('[SystemStore] fetchAll failed:', err)
    }
  }

  function connectWs() {
    if (ws) return
    ws = createMonitorWs({
      onConnect: () => { connected.value = true },
      onClose: () => { connected.value = false },
      onMessage: (msg) => {
        if (msg.type === 'system_data') {
          if (msg.performance) {
            performance.value = { ...performance.value, ...msg.performance }
          }
          if (Array.isArray(msg.modules)) {
            modules.value = msg.modules
          }
          lastUpdate.value = Date.now()
        }
      },
    })
  }

  function disconnect() {
    ws?.close()
    ws = null
  }

  return {
    connected,
    performance,
    modules,
    halDevices,
    lastUpdate,
    error,
    init,
    fetchAll,
    disconnect,
  }
})
