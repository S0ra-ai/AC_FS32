import { request } from '../request'
import type { ApiResponse } from '../types'

interface Notification {
  id: string
  title: string
  message: string
  type: 'device' | 'task' | 'system' | 'message' | 'warning' | 'error'
  read: boolean
  created_at: string
  link?: string
  metadata?: Record<string, any>
  actions?: Array<{
    label: string
    action: 'navigate' | 'execute'
    url?: string
  }>
}

interface GetNotificationsParams {
  limit?: number
  offset?: number
  sort?: 'newest' | 'oldest'
  filter?: string
}

export const notificationsApi = {
  async getNotifications(params: GetNotificationsParams): Promise<Notification[]> {
    const res = await request.get<ApiResponse<Notification[]>>('/api/notifications', {
      params,
    })
    return res.data
  },

  async getNotification(id: string): Promise<Notification> {
    const res = await request.get<ApiResponse<Notification>>(
      `/api/notifications/${id}`
    )
    return res.data
  },

  async markAsRead(id: string): Promise<void> {
    await request.post(`/api/notifications/${id}/read`)
  },

  async markAllAsRead(): Promise<void> {
    await request.post('/api/notifications/read-all')
  },

  async deleteNotification(id: string): Promise<void> {
    await request.delete(`/api/notifications/${id}`)
  },

  async executeAction(id: string, action: string): Promise<void> {
    await request.post(`/api/notifications/${id}/action`, {
      action,
    })
  },
}

export type { Notification, GetNotificationsParams }
