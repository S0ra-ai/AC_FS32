<template>
  <view class="page">
    <desktop-sidebar />
    <bottom-tab-bar />

    <!-- 头部 -->
    <view class="header">
      <text class="header-title">对话历史</text>
      <button class="header-btn" @click="clearHistory">清除</button>
    </view>

    <scroll-view
      class="content"
      scroll-y
      @refresherrefresh="onRefresh"
      :refresher-triggered="refreshing"
      refresher-enabled
    >
      <skeleton v-if="loading" variant="list" :lines="5" />

      <view v-else class="conversations">
        <!-- 日期分组 -->
        <view v-for="(group, date) in groupedConversations" :key="date" class="conversation-group">
          <text class="group-date">{{ formatGroupDate(date as string) }}</text>
          
          <view
            v-for="conv in group"
            :key="conv.id"
            class="conversation-item"
            @click="openConversation(conv.id)"
          >
            <view class="conv-content">
              <text class="conv-title">{{ getConvTitle(conv) }}</text>
              <text class="conv-preview">{{ conv.last_message || '无消息' }}</text>
            </view>
            <view class="conv-actions">
              <button class="action-btn" @click.stop="togglePin(conv.id)">
                <BaseIcon :name="conv.pinned ? 'pin-off' : 'pin'" :size="16" aria-hidden />
              </button>
              <button class="action-btn" @click.stop="deleteConv(conv.id)">
                <BaseIcon name="trash" :size="16" aria-hidden />
              </button>
            </view>
          </view>
        </view>

        <!-- 空状态 -->
        <view v-if="Object.keys(groupedConversations).length === 0" class="empty-state">
          <BaseIcon class="empty-icon" name="message" :size="32" :stroke-width="1.8" aria-hidden />
          <text class="empty-text">暂无对话历史</text>
        </view>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from 'vue'
import { conversationApi } from '@/api/modules/conversation'
import Toast from '@/components/Toast.vue'
import BaseIcon from '@/components/_base/Icon.vue'

interface Conversation {
  id: string
  title?: string
  last_message?: string
  created_at: string
  pinned?: boolean
}

const toastRef = ref<InstanceType<typeof Toast>>()
const loading = ref(true)
const refreshing = ref(false)
const conversations = ref<Conversation[]>([])

const groupedConversations = computed(() => {
  const groups: Record<string, Conversation[]> = {}
  
  // 先排序：置顶的放在前面
  const sorted = [...conversations.value].sort((a, b) => {
    if (a.pinned && !b.pinned) return -1
    if (!a.pinned && b.pinned) return 1
    return new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  })

  sorted.forEach(conv => {
    const date = conv.created_at.split('T')[0]
    if (!groups[date]) groups[date] = []
    groups[date].push(conv)
  })

  return groups
})

function formatGroupDate(dateStr: string): string {
  const date = new Date(dateStr)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const yesterday = new Date(today)
  yesterday.setDate(yesterday.getDate() - 1)
  const convDate = new Date(dateStr)

  if (convDate >= today) return '今天'
  if (convDate >= yesterday) return '昨天'
  
  return date.toLocaleDateString('zh-CN')
}

function getConvTitle(conv: Conversation): string {
  return conv.title || `对话 ${conv.id.substring(0, 8)}`
}

async function loadConversations() {
  loading.value = true
  try {
    const res = await conversationApi.getConversations()
    conversations.value = res?.data ?? []
  } catch (e: any) {
    toastRef.value?.show({
      message: '加载对话历史失败',
      type: 'error',
    })
  } finally {
    loading.value = false
  }
}

async function onRefresh() {
  refreshing.value = true
  await loadConversations()
  refreshing.value = false
}

function openConversation(id: string) {
  uni.navigateTo({
    url: `/pages/conversation/conversation?id=${id}`,
  })
}

async function togglePin(id: string) {
  const conv = conversations.value.find(c => c.id === id)
  if (conv) {
    conv.pinned = !conv.pinned
    toastRef.value?.show({
      message: conv.pinned ? '已置顶' : '已取消置顶',
      type: 'success',
      duration: 1000,
    })
  }
}

async function deleteConv(id: string) {
  uni.showModal({
    title: '确认删除',
    content: '删除对话记录后无法恢复',
    confirmText: '删除',
    cancelText: '取消',
    success(res) {
      if (res.confirm) {
        conversations.value = conversations.value.filter(c => c.id !== id)
        toastRef.value?.show({
          message: '已删除',
          type: 'success',
        })
      }
    },
  })
}

async function clearHistory() {
  uni.showModal({
    title: '清除所有历史记录',
    content: '此操作无法撤销',
    confirmText: '清除',
    cancelText: '取消',
    success(res) {
      if (res.confirm) {
        conversations.value = []
        toastRef.value?.show({
          message: '已清除全部历史记录',
          type: 'success',
        })
      }
    },
  })
}

onMounted(() => {
  loadConversations()
})
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: #f5f7fa;
}

.header {
  background: #fff;
  padding: 16rpx 24rpx;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #f0f0f0;
  margin-top: 44px;
}

.header-title {
  font-size: 32rpx;
  font-weight: bold;
  color: #333;
}

.header-btn {
  padding: 8rpx 16rpx;
  background: #f0f0f0;
  border: none;
  border-radius: 8rpx;
  font-size: 24rpx;
  cursor: pointer;
  color: #666;
}

.content {
  flex: 1;
  overflow-y: auto;
}

.conversations {
  padding: 12rpx 0;
}

.conversation-group {
  margin-bottom: 0;
}

.group-date {
  display: block;
  padding: 12rpx 24rpx;
  background: #f5f7fa;
  color: #999;
  font-size: 22rpx;
  font-weight: bold;
  border-top: 1px solid #eee;
  border-bottom: 1px solid #eee;
}

.conversation-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12rpx 24rpx;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
  cursor: pointer;
  transition: all 0.2s;
}

.conversation-item:active {
  background: #f9f9f9;
}

.conv-content {
  display: flex;
  flex-direction: column;
  flex: 1;
}

.conv-title {
  font-size: 28rpx;
  font-weight: bold;
  color: #333;
  margin-bottom: 4rpx;
}

.conv-preview {
  font-size: 24rpx;
  color: #999;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 80%;
}

.conv-actions {
  display: flex;
  gap: 8rpx;
  margin-left: 12rpx;
}

.action-btn {
  padding: 8rpx 12rpx;
  border: none;
  background: transparent;
  font-size: 24rpx;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80rpx 40rpx;
  text-align: center;
}

.empty-icon {
  margin-bottom: 16rpx;
  color: #999;
}

.empty-text {
  font-size: 28rpx;
  color: #999;
}
</style>
