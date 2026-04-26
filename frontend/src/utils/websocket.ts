/**
 * WebSocket 管理器
 * 基于 uni.connectSocket 封装，支持自动重连、ping/pong、多通道
 */

type MessageHandler = (data: any) => void

interface WsOptions {
  url: string
  onMessage?: MessageHandler
  onConnect?: () => void
  onClose?: () => void
  reconnect?: boolean
  pingInterval?: number
}

export class WebSocketManager {
  private url: string
  private socket: UniApp.SocketTask | null = null
  private handlers: Map<string, MessageHandler[]> = new Map()
  private onConnectCb?: () => void
  private onCloseCb?: () => void
  private reconnectEnabled: boolean
  private reconnectDelay = 3000
  private maxReconnectDelay = 30000
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private pingTimer: ReturnType<typeof setInterval> | null = null
  private pingInterval: number
  private connected = false
  private destroyed = false

  constructor(options: WsOptions) {
    this.url = options.url
    this.onConnectCb = options.onConnect
    this.onCloseCb = options.onClose
    this.reconnectEnabled = options.reconnect !== false
    this.pingInterval = options.pingInterval || 30000
    if (options.onMessage) {
      this.on('*', options.onMessage)
    }
  }

  connect() {
    if (this.destroyed) return
    if (this.socket) {
      try { this.socket.close({}) } catch (_) {}
    }

    this.socket = uni.connectSocket({
      url: this.url,
      complete: () => {},
    })

    this.socket.onOpen(() => {
      console.log(`[WS] Connected: ${this.url}`)
      this.connected = true
      this.reconnectDelay = 3000
      this.startPing()
      this.onConnectCb?.()
    })

    this.socket.onMessage((res: { data: string }) => {
      try {
        const msg = JSON.parse(res.data)
        if (msg.type === 'ping') {
          this.send({ command: 'pong' })
          return
        }
        // Dispatch to type-specific handlers
        const typeHandlers = this.handlers.get(msg.type) || []
        typeHandlers.forEach((h) => h(msg))
        // Dispatch to wildcard handlers
        const wildcardHandlers = this.handlers.get('*') || []
        wildcardHandlers.forEach((h) => h(msg))
      } catch (e) {
        console.warn('[WS] Parse error:', e)
      }
    })

    this.socket.onClose(() => {
      console.log(`[WS] Closed: ${this.url}`)
      this.connected = false
      this.stopPing()
      this.onCloseCb?.()
      if (this.reconnectEnabled && !this.destroyed) {
        this.scheduleReconnect()
      }
    })

    this.socket.onError((err: any) => {
      console.error('[WS] Error:', err)
    })
  }

  on(type: string, handler: MessageHandler) {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, [])
    }
    this.handlers.get(type)!.push(handler)
  }

  off(type: string, handler?: MessageHandler) {
    if (!handler) {
      this.handlers.delete(type)
    } else {
      const list = this.handlers.get(type)
      if (list) {
        const idx = list.indexOf(handler)
        if (idx >= 0) list.splice(idx, 1)
      }
    }
  }

  send(data: any) {
    if (this.connected && this.socket) {
      this.socket.send({
        data: JSON.stringify(data),
        fail: (err) => console.warn('[WS] Send failed:', err),
      })
    }
  }

  private startPing() {
    this.stopPing()
    this.pingTimer = setInterval(() => {
      this.send({ command: 'pong' })
    }, this.pingInterval)
  }

  private stopPing() {
    if (this.pingTimer) {
      clearInterval(this.pingTimer)
      this.pingTimer = null
    }
  }

  private scheduleReconnect() {
    if (this.reconnectTimer) return
    console.log(`[WS] Reconnecting in ${this.reconnectDelay / 1000}s...`)
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null
      this.connect()
      // Exponential backoff
      this.reconnectDelay = Math.min(this.reconnectDelay * 1.5, this.maxReconnectDelay)
    }, this.reconnectDelay)
  }

  get isConnected() {
    return this.connected
  }

  close() {
    this.destroyed = true
    this.reconnectEnabled = false
    this.stopPing()
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
    if (this.socket) {
      try { this.socket.close({}) } catch (_) {}
      this.socket = null
    }
    this.handlers.clear()
  }
}

/** 获取 WebSocket 基础 URL */
export function getWsBaseUrl(): string {
  const httpBase = uni.getStorageSync('api_base_url') || 'http://localhost:8000'
  return httpBase.replace(/^http/, 'ws')
}

/** 创建监控 WebSocket (/ws) */
export function createMonitorWs(options?: Partial<WsOptions>): WebSocketManager {
  const ws = new WebSocketManager({
    url: `${getWsBaseUrl()}/ws`,
    ...options,
  })
  ws.connect()
  return ws
}

/** 创建设备级状态 WebSocket (/ws/monitor/{device_id}) */
export function createDeviceWs(deviceId: string, options?: Partial<WsOptions>): WebSocketManager {
  const ws = new WebSocketManager({
    url: `${getWsBaseUrl()}/ws/monitor/${encodeURIComponent(deviceId)}`,
    ...options,
  })
  ws.connect()
  return ws
}

/** 创建健身 WebSocket (/ws/fitness) */
export function createFitnessWs(options?: Partial<WsOptions>): WebSocketManager {
  const ws = new WebSocketManager({
    url: `${getWsBaseUrl()}/ws/fitness`,
    ...options,
  })
  ws.connect()
  return ws
}
