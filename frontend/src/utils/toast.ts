/**
 * Toast 通知工具函数
 * 提供全局 Toast 通知的便利 API
 *
 * 使用示例：
 *   import { successToast, errorToast, showToast } from '@/utils/toast'
 *
 *   // 快捷方式
 *   successToast('保存成功')
 *   errorToast('网络连接失败', 2000)
 *
 *   // 自定义选项
 *   showToast('Loading...', { type: 'loading', duration: 0, position: 'center' })
 */

import { getCurrentInstance, ComponentPublicInstance } from 'vue'

export type ToastType = 'success' | 'error' | 'warning' | 'info' | 'loading'
export type ToastPosition = 'top' | 'center' | 'bottom'

export interface ToastOptions {
  type?: ToastType
  duration?: number
  position?: ToastPosition
}

interface ToastComponent extends ComponentPublicInstance {
  show: (options: { message: string; type?: ToastType; duration?: number; position?: ToastPosition; id?: string }) => string
  remove: (id: string) => void
  clear: () => void
}

let toastInstance: ToastComponent | null = null

/**
 * 初始化 Toast 实例
 * 在 App.vue 中的 onMounted 中调用一次
 *
 * @param instance - Toast 组件实例
 */
export function initToast(instance: ComponentPublicInstance): void {
  toastInstance = instance as ToastComponent
}

/**
 * 检查 Toast 实例是否已初始化
 */
function ensureToastInstance(): ToastComponent {
  if (!toastInstance) {
    console.warn('Toast 实例未初始化。请在 App.vue 的 onMounted 中调用 initToast()')
    throw new Error('Toast 实例未初始化')
  }
  return toastInstance
}

/**
 * 显示 Toast 通知
 *
 * @param message - 通知文本
 * @param options - 配置选项
 * @returns Toast ID，可用于后续控制
 *
 * 示例：
 *   showToast('Processing...', { type: 'loading', duration: 0 })
 *   showToast('Done!', { type: 'success', duration: 1500, position: 'bottom' })
 */
export function showToast(message: string, options?: ToastOptions): string {
  const instance = ensureToastInstance()
  return instance.show({
    message,
    type: options?.type || 'info',
    duration: options?.duration ?? 1500,
    position: options?.position || 'center',
  })
}

/**
 * 显示成功 Toast
 *
 * @param message - 通知文本
 * @param duration - 显示时长（毫秒），默认 1500
 *
 * 示例：
 *   successToast('保存成功')
 *   successToast('上传完成', 2000)
 */
export function successToast(message: string, duration: number = 1500): string {
  return showToast(message, { type: 'success', duration })
}

/**
 * 显示错误 Toast
 *
 * @param message - 通知文本
 * @param duration - 显示时长（毫秒），默认 2000
 *
 * 示例：
 *   errorToast('网络连接失败')
 *   errorToast('操作失败，请重试', 2500)
 */
export function errorToast(message: string, duration: number = 2000): string {
  return showToast(message, { type: 'error', duration })
}

/**
 * 显示警告 Toast
 *
 * @param message - 通知文本
 * @param duration - 显示时长（毫秒），默认 2000
 *
 * 示例：
 *   warningToast('请确认删除')
 *   warningToast('网络较慢', 2500)
 */
export function warningToast(message: string, duration: number = 2000): string {
  return showToast(message, { type: 'warning', duration })
}

/**
 * 显示信息 Toast
 *
 * @param message - 通知文本
 * @param duration - 显示时长（毫秒），默认 1500
 *
 * 示例：
 *   infoToast('已收到您的反馈')
 *   infoToast('更新信息', 2000)
 */
export function infoToast(message: string, duration: number = 1500): string {
  return showToast(message, { type: 'info', duration })
}

/**
 * 显示加载 Toast（持续显示）
 * 返回 Toast ID，可使用 removeToast() 来关闭
 *
 * @param message - 通知文本
 *
 * 示例：
 *   const toastId = loadingToast('上传中...')
 *   // ... 做一些事情 ...
 *   removeToast(toastId)
 */
export function loadingToast(message: string): string {
  return showToast(message, { type: 'loading', duration: 0 })
}

/**
 * 移除指定 Toast
 *
 * @param id - Toast ID
 */
export function removeToast(id: string): void {
  const instance = ensureToastInstance()
  instance.remove(id)
}

/**
 * 清除所有 Toast
 */
export function clearToasts(): void {
  if (!toastInstance) return
  toastInstance.clear()
}
