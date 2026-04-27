import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { errorToast, infoToast, successToast, warningToast } from '@/utils/toast'

export type NotificationSeverity = 'success' | 'info' | 'warning' | 'error'

export interface NotificationItem {
  id: string
  title: string
  message?: string
  severity: NotificationSeverity
  createdAt: number
  read: boolean
  sticky: boolean
}

export interface PushNotificationInput {
  title: string
  message?: string
  severity?: NotificationSeverity
  sticky?: boolean
  toast?: boolean
}

let notificationSeq = 0
const MAX_NOTIFICATIONS = 100

export const useNotificationsStore = defineStore('notifications', () => {
  const items = ref<NotificationItem[]>([])

  const unreadCount = computed(() => items.value.filter(item => !item.read).length)
  const latest = computed(() => items.value[0] ?? null)
  const bySeverity = computed(() => {
    return items.value.reduce<Record<NotificationSeverity, NotificationItem[]>>(
      (acc, item) => {
        acc[item.severity].push(item)
        return acc
      },
      { success: [], info: [], warning: [], error: [] },
    )
  })
  const hasCriticalUnread = computed(() => items.value.some(item => !item.read && item.severity === 'error'))

  function push(input: PushNotificationInput): NotificationItem {
    const item: NotificationItem = {
      id: `notification-${Date.now()}-${++notificationSeq}`,
      title: input.title,
      message: input.message,
      severity: input.severity || 'info',
      createdAt: Date.now(),
      read: false,
      sticky: input.sticky ?? false,
    }
    items.value.unshift(item)
    if (items.value.length > MAX_NOTIFICATIONS) {
      items.value = items.value.slice(0, MAX_NOTIFICATIONS)
    }
    if (input.toast !== false) {
      const text = item.message || item.title
      if (item.severity === 'success') successToast(text)
      else if (item.severity === 'warning') warningToast(text)
      else if (item.severity === 'error') errorToast(text)
      else infoToast(text)
    }
    return item
  }

  function markRead(id: string): void {
    const item = items.value.find(next => next.id === id)
    if (item) item.read = true
  }

  function markAllRead(): void {
    items.value.forEach(item => { item.read = true })
  }

  function remove(id: string): void {
    items.value = items.value.filter(item => item.id !== id)
  }

  function clear(options: { includeSticky?: boolean } = {}): void {
    items.value = options.includeSticky ? [] : items.value.filter(item => item.sticky)
  }

  return {
    items,
    unreadCount,
    latest,
    bySeverity,
    hasCriticalUnread,
    push,
    markRead,
    markAllRead,
    remove,
    clear,
  }
})
