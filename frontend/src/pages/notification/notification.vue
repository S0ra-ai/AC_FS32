<template>
  <view class="page">
    <desktop-sidebar />
    <bottom-tab-bar />

    <!-- 头部 -->
    <view class="header">
      <text class="header-title">通知</text>
      <button v-if="unreadCount > 0" class="mark-read-btn" @click="markAllAsRead">
        全部已读
      </button>
    </view>

    <!-- 筛选 -->
    <view class="filter-bar">
      <view
        v-for="filter in filters"
        :key="filter.key"
        :class="['filter-btn', { active: activeFilter === filter.key }]"
        @click="activeFilter = filter.key"
      >
        <text>{{ filter.label }}</text>
        <text v-if="filter.count" class="filter-count">{{ filter.count }}</text>
      </view>
    </view>

    <!-- 通知列表 -->
    <ErrorBoundary title="通知加载失败" message="请检查网络或稍后重试。">
      <scroll-view
        class="content"
        scroll-y
        @refresherrefresh="onRefresh"
        :refresher-triggered="refreshing"
        refresher-enabled
      >
        <skeleton v-if="loading" variant="list" :lines="5" />

        <view v-else-if="filteredNotifications.length > 0" class="notifications-list">
          <view
            v-for="notification in filteredNotifications"
            :key="notification.id"
            :class="['notification-item', { unread: !notification.read }]"
            @click="openNotification(notification)"
          >
            <view class="notification-icon">
              <BaseIcon
                :name="getIconName(notification.type)"
                :size="20"
                aria-hidden
              />
            </view>

            <view class="notification-content">
              <view class="notification-header">
                <text class="notification-title">{{ notification.title }}</text>
                <text class="notification-time">{{ formatTime(notification.created_at) }}</text>
              </view>
              <text class="notification-message">{{ notification.message }}</text>
              <view v-if="notification.metadata" class="notification-meta">
                <text v-for="(value, key) in notification.metadata" :key="key" class="meta-tag">
                  {{ key }}: {{ value }}
                </text>
              </view>
            </view>

            <view class="notification-actions">
              <button
                v-if="notification.actions && notification.actions.length > 0"
                class="action-btn"
                @click.stop="executeAction(notification, notification.actions[0])"
              >
                {{ notification.actions[0].label }}
              </button>
              <button
                class="close-btn"
                @click.stop="deleteNotification(notification)"
              >
                <BaseIcon name="x" :size="16" aria-hidden />
              </button>
            </view>
          </view>
        </view>

        <view v-else class="empty-state">
          <BaseIcon class="empty-icon" name="bell-off" :size="40" aria-hidden />
          <text class="empty-text">
            {{ activeFilter === 'all' ? '暂无通知' : '暂无通知' }}
          </text>
          <button v-if="activeFilter !== 'all'" class="empty-btn" @click="activeFilter = 'all'">
            查看全部
          </button>
        </view>

        <view style="height: 100rpx;" />
      </scroll-view>
    </ErrorBoundary>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { notificationsApi } from '@/api'
import { successToast, errorToastFromError } from '@/utils/toast'
import BaseIcon from '@/components/_base/Icon.vue'
import ErrorBoundary from '@/components/ErrorBoundary.vue'
import Skeleton from '@/components/Skeleton.vue'
import Toast from '@/components/Toast.vue'
import BottomTabBar from '@/components/BottomTabBar.vue'

const statusBarHeight = getStatusBarHeight()

const loading = ref(true)
const refreshing = ref(false)
const activeFilter = ref('all')
const notifications = ref<any[]>([])
const toastRef = ref<any>(null)

const filters = computed(() => [
  {
    key: 'all',
    label: '全部',
    count: notifications.value.length,
  },
  {
    key: 'unread',
    label: '未读',
    count: notifications.value.filter((n) => !n.read).length,
  },
  {
    key: 'device',
    label: '设备',
    count: notifications.value.filter((n) => n.type === 'device').length,
  },
  {
    key: 'task',
    label: '任务',
    count: notifications.value.filter((n) => n.type === 'task').length,
  },
  {
    key: 'system',
    label: '系统',
    count: notifications.value.filter((n) => n.type === 'system').length,
  },
])

const unreadCount = computed(() => {
  return notifications.value.filter((n) => !n.read).length
})

const filteredNotifications = computed(() => {
  if (activeFilter.value === 'all') {
    return notifications.value
  }
  if (activeFilter.value === 'unread') {
    return notifications.value.filter((n) => !n.read)
  }
  return notifications.value.filter((n) => n.type === activeFilter.value)
})

function getIconName(type: string): string {
  const iconMap: Record<string, string> = {
    device: 'device',
    task: 'clipboard-list',
    system: 'alert-circle',
    message: 'message-circle',
    warning: 'alert-triangle',
    error: 'alert-octagon',
  }
  return iconMap[type] || 'bell'
}

function formatTime(timestamp: string): string {
  if (!timestamp) return ''
  const date = new Date(timestamp)
  const now = new Date()
  const diffMs = now.getTime() - date.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffMins < 1) return '刚刚'
  if (diffMins < 60) return `${diffMins}分钟前`
  if (diffHours < 24) return `${diffHours}小时前`
  if (diffDays < 7) return `${diffDays}天前`

  return date.toLocaleDateString('zh-CN')
}

async function loadNotifications(): Promise<void> {
  loading.value = true
  try {
    const res = await notificationsApi.getNotifications({
      limit: 100,
      sort: 'newest',
    })
    notifications.value = Array.isArray(res) ? res : (res?.data ?? [])
  } catch (e) {
    errorToastFromError(e, '加载通知失败')
  } finally {
    loading.value = false
  }
}

async function onRefresh(): Promise<void> {
  refreshing.value = true
  await loadNotifications()
  refreshing.value = false
  successToast('已更新', 1000)
}

async function markAsRead(notification: any): Promise<void> {
  if (notification.read) return

  try {
    await notificationsApi.markAsRead(notification.id)
    notification.read = true
  } catch (e) {
    console.error('Mark as read failed:', e)
  }
}

async function markAllAsRead(): Promise<void> {
  try {
    await notificationsApi.markAllAsRead()
    notifications.value.forEach((n) => {
      n.read = true
    })
    successToast('已标记为已读')
  } catch (e) {
    errorToastFromError(e, '操作失败')
  }
}

async function deleteNotification(notification: any): Promise<void> {
  try {
    await notificationsApi.deleteNotification(notification.id)
    const idx = notifications.value.findIndex((n) => n.id === notification.id)
    if (idx >= 0) {
      notifications.value.splice(idx, 1)
    }
    successToast('已删除', 1000)
  } catch (e) {
    errorToastFromError(e, '删除失败')
  }
}

async function executeAction(notification: any, action: any): Promise<void> {
  try {
    await markAsRead(notification)

    if (action.action === 'navigate') {
      uni.navigateTo({
        url: action.url || '/pages/index/index',
      })
    } else if (action.action === 'execute') {
      await notificationsApi.executeAction(notification.id, action.action)
      successToast(action.label)
    }
  } catch (e) {
    errorToastFromError(e, '操作失败')
  }
}

async function openNotification(notification: any): Promise<void> {
  await markAsRead(notification)

  if (notification.link) {
    uni.navigateTo({
      url: notification.link,
    })
  }
}

onMounted(() => {
  loadNotifications()
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #f5f5f5;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  background: #fff;
  border-bottom: 1px solid #eee;
  position: sticky;
  top: 0;
  z-index: 10;
}

.header-title {
  font-size: 18px;
  font-weight: bold;
  color: #333;
  flex: 1;
}

.mark-read-btn {
  background: none;
  border: none;
  color: #4361ee;
  font-size: 14px;
  cursor: pointer;
  padding: 8px 12px;
}

.mark-read-btn:active {
  opacity: 0.7;
}

/* 筛选条 */
.filter-bar {
  display: flex;
  gap: 12px;
  padding: 12px 16px;
  background: #fff;
  border-bottom: 1px solid #eee;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.filter-bar::-webkit-scrollbar {
  height: 3px;
}

.filter-bar::-webkit-scrollbar-thumb {
  background: #ddd;
  border-radius: 3px;
}

.filter-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  border: 1px solid #eee;
  border-radius: 16px;
  background: #fff;
  color: #666;
  font-size: 13px;
  font-weight: bold;
  white-space: nowrap;
  cursor: pointer;
  transition: all 0.2s;
}

.filter-btn:active {
  background: #f5f5f5;
}

.filter-btn.active {
  background: #4361ee;
  color: #fff;
  border-color: #4361ee;
}

.filter-count {
  display: inline-block;
  background: rgba(255, 255, 255, 0.3);
  padding: 2px 6px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: bold;
}

.filter-btn.active .filter-count {
  background: rgba(255, 255, 255, 0.5);
}

/* 内容区 */
.content {
  flex: 1;
  overflow-y: auto;
}

.notifications-list {
  display: flex;
  flex-direction: column;
}

.notification-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px;
  border-bottom: 1px solid #eee;
  background: #fff;
  cursor: pointer;
  transition: all 0.2s;
}

.notification-item:active {
  background: #f9f9f9;
}

.notification-item.unread {
  background: #f0f4ff;
  border-left: 4px solid #4361ee;
}

.notification-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  background: #f5f5f5;
  border-radius: 50%;
  color: #4361ee;
  flex-shrink: 0;
}

.notification-content {
  flex: 1;
  min-width: 0;
}

.notification-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.notification-title {
  font-size: 15px;
  font-weight: bold;
  color: #333;
  flex: 1;
}

.notification-time {
  font-size: 12px;
  color: #999;
  margin-left: 8px;
  flex-shrink: 0;
}

.notification-message {
  display: block;
  font-size: 14px;
  color: #666;
  line-height: 1.4;
  margin-bottom: 6px;
}

.notification-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.meta-tag {
  display: inline-block;
  background: #f0f0f0;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  color: #666;
}

.notification-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.action-btn {
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 6px 12px;
  font-size: 12px;
  font-weight: bold;
  cursor: pointer;
  white-space: nowrap;
}

.action-btn:active {
  opacity: 0.8;
}

.close-btn {
  background: none;
  border: none;
  color: #999;
  padding: 6px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.close-btn:active {
  color: #666;
}

/* 空状态 */
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 20px;
  text-align: center;
}

.empty-icon {
  margin-bottom: 16px;
  color: #ccc;
}

.empty-text {
  font-size: 14px;
  color: #999;
  margin-bottom: 16px;
}

.empty-btn {
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 8px 16px;
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
}

.empty-btn:active {
  opacity: 0.8;
}
</style>
