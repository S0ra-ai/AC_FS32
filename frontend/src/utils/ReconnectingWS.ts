export type WsMessage = {
  type: string
  [key: string]: unknown
}

export type WsMessageHandler<T extends WsMessage = WsMessage> = (data: T) => void

export interface ReconnectingWSOptions<T extends WsMessage = WsMessage> {
  url: string
  onMessage?: WsMessageHandler<T>
  onConnect?: () => void
  onClose?: (event?: WsCloseEvent) => void
  onError?: (error: unknown) => void
  reconnect?: boolean
  pingInterval?: number
  idleTimeout?: number
  initialReconnectDelay?: number
  maxReconnectDelay?: number
  jitterRatio?: number
}

export interface WsCloseEvent {
  code?: number
  reason?: string
}

export const WS_HEARTBEAT_INTERVAL_MS = 30000
export const WS_IDLE_TIMEOUT_MS = 60000
export const WS_CLOSE_AUTH_REQUIRED = 4000
export const WS_CLOSE_AUTH_INVALID = 4001
export const WS_CLOSE_AUTH_FORBIDDEN = 4002
export const WS_CLOSE_IDLE_TIMEOUT = 4408

const NO_RECONNECT_CODES = new Set([
  WS_CLOSE_AUTH_REQUIRED,
  WS_CLOSE_AUTH_INVALID,
  WS_CLOSE_AUTH_FORBIDDEN,
])

function now() {
  return Date.now()
}

function hasNetworkEvents(): boolean {
  const target = globalThis as any
  return typeof target.addEventListener === 'function' && typeof target.removeEventListener === 'function'
}

export class ReconnectingWS<T extends WsMessage = WsMessage> {
  private url: string
  private socket: UniApp.SocketTask | null = null
  private handlers: Map<string, WsMessageHandler<T>[]> = new Map()
  private onConnectCb?: () => void
  private onCloseCb?: (event?: WsCloseEvent) => void
  private onErrorCb?: (error: unknown) => void
  private reconnectEnabled: boolean
  private reconnectDelay: number
  private initialReconnectDelay: number
  private maxReconnectDelay: number
  private jitterRatio: number
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null
  private pingInterval: number
  private idleTimeout: number
  private lastReceivedAt = 0
  private connected = false
  private destroyed = false
  private offline = false

  constructor(options: ReconnectingWSOptions<T>) {
    this.url = options.url
    this.onConnectCb = options.onConnect
    this.onCloseCb = options.onClose
    this.onErrorCb = options.onError
    this.reconnectEnabled = options.reconnect !== false
    this.initialReconnectDelay = options.initialReconnectDelay || 1000
    this.reconnectDelay = this.initialReconnectDelay
    this.maxReconnectDelay = options.maxReconnectDelay || 30000
    this.jitterRatio = options.jitterRatio ?? 0.3
    this.pingInterval = options.pingInterval || WS_HEARTBEAT_INTERVAL_MS
    this.idleTimeout = options.idleTimeout || WS_IDLE_TIMEOUT_MS
    if (options.onMessage) {
      this.on('*', options.onMessage)
    }
    this.bindNetworkEvents()
  }

  connect() {
    if (this.destroyed || this.offline) return
    this.clearReconnectTimer()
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
      this.reconnectDelay = this.initialReconnectDelay
      this.markActivity()
      this.startHeartbeat()
      this.onConnectCb?.()
    })

    this.socket.onMessage((res: { data: string | ArrayBuffer }) => {
      this.markActivity()
      if (typeof res.data !== 'string') {
        return
      }
      try {
        const msg = JSON.parse(res.data) as T
        if (msg.type === 'ping') {
          this.send({ type: 'pong', timestamp: msg.timestamp } as unknown as Partial<T>)
          return
        }
        this.dispatch(msg)
      } catch (e) {
        console.warn('[WS] Parse error:', e)
      }
    })

    this.socket.onClose((event?: WsCloseEvent) => {
      console.log(`[WS] Closed: ${this.url}`)
      this.connected = false
      this.stopHeartbeat()
      this.onCloseCb?.(event)
      if (this.shouldReconnect(event)) {
        this.scheduleReconnect()
      }
    })

    this.socket.onError((err: unknown) => {
      console.error('[WS] Error:', err)
      this.onErrorCb?.(err)
    })
  }

  on(type: string, handler: WsMessageHandler<T>) {
    if (!this.handlers.has(type)) {
      this.handlers.set(type, [])
    }
    this.handlers.get(type)!.push(handler)
  }

  off(type: string, handler?: WsMessageHandler<T>) {
    if (!handler) {
      this.handlers.delete(type)
      return
    }
    const list = this.handlers.get(type)
    if (list) {
      const idx = list.indexOf(handler)
      if (idx >= 0) list.splice(idx, 1)
    }
  }

  send(data: Partial<T> | Record<string, unknown>) {
    if (this.connected && this.socket) {
      this.socket.send({
        data: JSON.stringify(data),
        fail: (err) => console.warn('[WS] Send failed:', err),
      })
    }
  }

  close() {
    this.destroyed = true
    this.reconnectEnabled = false
    this.stopHeartbeat()
    this.clearReconnectTimer()
    this.unbindNetworkEvents()
    if (this.socket) {
      try { this.socket.close({}) } catch (_) {}
      this.socket = null
    }
    this.handlers.clear()
  }

  get isConnected() {
    return this.connected
  }

  private dispatch(msg: T) {
    const typeHandlers = this.handlers.get(msg.type) || []
    typeHandlers.forEach((handler) => handler(msg))
    const wildcardHandlers = this.handlers.get('*') || []
    wildcardHandlers.forEach((handler) => handler(msg))
  }

  private startHeartbeat() {
    this.stopHeartbeat()
    this.heartbeatTimer = setInterval(() => {
      if (!this.connected) return
      if (now() - this.lastReceivedAt > this.idleTimeout) {
        console.warn(`[WS] Idle timeout: ${this.url}`)
        try { this.socket?.close({ code: WS_CLOSE_IDLE_TIMEOUT, reason: 'idle timeout' } as any) } catch (_) {}
        this.connected = false
        this.stopHeartbeat()
        if (this.reconnectEnabled && !this.destroyed) {
          this.scheduleReconnect()
        }
        return
      }
      this.send({ type: 'ping', timestamp: now() } as unknown as Partial<T>)
    }, this.pingInterval)
  }

  private stopHeartbeat() {
    if (this.heartbeatTimer) {
      clearInterval(this.heartbeatTimer)
      this.heartbeatTimer = null
    }
  }

  private markActivity() {
    this.lastReceivedAt = now()
  }

  private shouldReconnect(event?: WsCloseEvent): boolean {
    if (!this.reconnectEnabled || this.destroyed || this.offline) {
      return false
    }
    if (event?.code && NO_RECONNECT_CODES.has(event.code)) {
      return false
    }
    return true
  }

  private scheduleReconnect() {
    if (this.reconnectTimer || this.offline) return
    const jitter = this.reconnectDelay * this.jitterRatio * Math.random()
    const delay = Math.min(this.reconnectDelay + jitter, this.maxReconnectDelay)
    console.log(`[WS] Reconnecting in ${Math.round(delay)}ms...`)
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null
      this.connect()
    }, delay)
    this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay)
  }

  private clearReconnectTimer() {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
  }

  private bindNetworkEvents() {
    if (!hasNetworkEvents()) return
    const target = globalThis as any
    target.addEventListener('online', this.handleOnline)
    target.addEventListener('offline', this.handleOffline)
  }

  private unbindNetworkEvents() {
    if (!hasNetworkEvents()) return
    const target = globalThis as any
    target.removeEventListener('online', this.handleOnline)
    target.removeEventListener('offline', this.handleOffline)
  }

  private handleOnline = () => {
    this.offline = false
    if (this.reconnectEnabled && !this.destroyed && !this.connected) {
      this.reconnectDelay = this.initialReconnectDelay
      this.connect()
    }
  }

  private handleOffline = () => {
    this.offline = true
    this.clearReconnectTimer()
  }
}
