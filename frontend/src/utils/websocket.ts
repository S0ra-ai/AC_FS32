/**
 * WebSocket 管理器
 * 基于 uni.connectSocket 封装统一重连、心跳与空闲超时策略。
 */

import {
  ReconnectingWS,
  type ReconnectingWSOptions,
  type WsMessage,
  type WsMessageHandler,
} from './ReconnectingWS'

export type { WsMessage, WsMessageHandler }

export interface WsOptions<T extends WsMessage = WsMessage> extends ReconnectingWSOptions<T> {}

export class WebSocketManager<T extends WsMessage = WsMessage> extends ReconnectingWS<T> {
  constructor(options: WsOptions<T>) {
    super(options)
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
