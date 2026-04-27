<template>
  <view class="page">
    <desktop-sidebar />

    <!-- 头部 -->
    <view class="header">
      <button class="back-btn" @click="goBack">← 返回</button>
      <text class="header-title">{{ device?.name || '分享设备' }}</text>
      <view style="width: 44px" />
    </view>

    <scroll-view class="content" scroll-y>
      <skeleton v-if="loading" variant="card" :lines="8" />

      <view v-else-if="device" class="share-container">
        <!-- 邀请码部分 -->
        <view class="section">
          <text class="section-title">邀请码</text>
          <view class="invite-code-box">
            <text class="invite-code">{{ inviteCode }}</text>
            <button class="copy-btn" @click="copyInviteCode">
              <BaseIcon name="copy" :size="16" aria-hidden />
              复制
            </button>
          </view>
          <text class="invite-hint">邀请码24小时内有效</text>
        </view>

        <!-- 分享方式 -->
        <view class="section">
          <text class="section-title">分享方式</text>
          <view class="share-methods">
            <view class="share-method" @click="shareVia('wechat')">
              <BaseIcon class="share-icon" name="message-circle" :size="28" aria-hidden />
              <text>微信</text>
            </view>
            <view class="share-method" @click="shareVia('qq')">
              <BaseIcon class="share-icon" name="share-2" :size="28" aria-hidden />
              <text>QQ</text>
            </view>
            <view class="share-method" @click="shareVia('link')">
              <BaseIcon class="share-icon" name="link" :size="28" aria-hidden />
              <text>链接</text>
            </view>
            <view class="share-method" @click="shareVia('more')">
              <BaseIcon class="share-icon" name="more-horizontal" :size="28" aria-hidden />
              <text>更多</text>
            </view>
          </view>
        </view>

        <!-- 已分享用户 -->
        <view class="section">
          <view class="section-header">
            <text class="section-title">已分享用户</text>
            <text class="user-count">{{ sharedUsers.length }}</text>
          </view>
          <view v-if="sharedUsers.length > 0" class="user-list">
            <view v-for="user in sharedUsers" :key="user.id" class="user-item">
              <view class="user-info">
                <view class="user-avatar" :style="{ backgroundColor: getAvatarColor(user.id) }">
                  {{ user.username.charAt(0).toUpperCase() }}
                </view>
                <view class="user-details">
                  <text class="user-name">{{ user.username }}</text>
                  <text class="user-email">{{ user.email }}</text>
                  <text class="user-permission">权限: {{ getPermissionText(user.permission) }}</text>
                </view>
              </view>
              <view class="user-actions">
                <button class="action-btn" @click="editPermission(user)">
                  <BaseIcon name="settings" :size="16" aria-hidden />
                </button>
                <button class="action-btn danger" @click="removeUser(user)">
                  <BaseIcon name="trash-2" :size="16" aria-hidden />
                </button>
              </view>
            </view>
          </view>
          <view v-else class="empty-users">
            <text>暂无分享用户</text>
          </view>
        </view>

        <!-- 权限管理 -->
        <view class="section">
          <text class="section-title">权限管理</text>
          <view class="permission-list">
            <view v-for="perm in permissions" :key="perm.key" class="permission-item">
              <view class="permission-label">
                <text class="permission-name">{{ perm.name }}</text>
                <text class="permission-desc">{{ perm.desc }}</text>
              </view>
              <input
                type="checkbox"
                class="permission-checkbox"
                :checked="defaultPermissions.includes(perm.key)"
                @change="togglePermission(perm.key)"
              />
            </view>
          </view>
        </view>

        <!-- 操作按钮 -->
        <view class="actions">
          <button class="btn btn-primary" @click="applyPermissions">应用权限</button>
          <button class="btn btn-secondary" @click="goBack">取消</button>
        </view>
      </view>

      <view v-else class="empty-state">
        <BaseIcon class="empty-icon" name="device" :size="32" :stroke-width="1.8" aria-hidden />
        <text class="empty-text">设备未找到</text>
      </view>

      <view style="height: 100rpx;" />
    </scroll-view>

    <toast ref="toastRef" />
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { getStatusBarHeight } from '@/utils/platform'
import { deviceApi } from '@/api'
import { successToast, errorToastFromError } from '@/utils/toast'
import BaseIcon from '@/components/_base/Icon.vue'
import Toast from '@/components/Toast.vue'
import Skeleton from '@/components/Skeleton.vue'

const route = useRoute()
const deviceId = ref(route.params.id as string || '')
const statusBarHeight = getStatusBarHeight()

const loading = ref(true)
const device = ref<any>(null)
const inviteCode = ref('')
const sharedUsers = ref<any[]>([])
const toastRef = ref<any>(null)

const permissions = [
  { key: 'view', name: '查看', desc: '查看设备状态和信息' },
  { key: 'control', name: '控制', desc: '远程控制设备' },
  { key: 'edit', name: '编辑', desc: '修改设备配置' },
  { key: 'share', name: '分享', desc: '与他人分享设备' },
  { key: 'delete', name: '删除', desc: '删除设备访问权限' },
]

const defaultPermissions = ref(['view', 'control'])

function getPermissionText(perm: string): string {
  const permMap: Record<string, string> = {
    view: '仅查看',
    control: '控制权',
    edit: '编辑',
    admin: '管理员',
  }
  return permMap[perm] || perm
}

function getAvatarColor(userId: string): string {
  const colors = ['#4361ee', '#f72585', '#ff006e', '#ff9e1b', '#00b4d8']
  return colors[userId.charCodeAt(0) % colors.length]
}

function togglePermission(key: string): void {
  const idx = defaultPermissions.value.indexOf(key)
  if (idx >= 0) {
    defaultPermissions.value.splice(idx, 1)
  } else {
    defaultPermissions.value.push(key)
  }
}

async function loadDevice(): Promise<void> {
  loading.value = true
  try {
    if (!deviceId.value) {
      throw new Error('Device ID not found')
    }
    const res = await deviceApi.getDeviceDetail(deviceId.value)
    device.value = res
    inviteCode.value = generateInviteCode()
    await loadSharedUsers()
  } catch (e) {
    errorToastFromError(e, '加载设备失败')
  } finally {
    loading.value = false
  }
}

async function loadSharedUsers(): Promise<void> {
  try {
    const res = await deviceApi.getSharedUsers(deviceId.value)
    sharedUsers.value = Array.isArray(res) ? res : (res?.data ?? [])
  } catch (e) {
    console.error('Load shared users failed:', e)
  }
}

function generateInviteCode(): string {
  return 'INV' + Math.random().toString(36).substring(2, 8).toUpperCase()
}

async function copyInviteCode(): Promise<void> {
  try {
    uni.setClipboardData({
      data: inviteCode.value,
      success: () => {
        successToast('已复制邀请码')
      },
    })
  } catch (e) {
    errorToastFromError(e, '复制失败')
  }
}

function shareVia(method: string): void {
  const shareText = `我在AC_FS32分享了设备"${device.value?.name}"，邀请码: ${inviteCode.value}`
  if (method === 'link') {
    uni.setClipboardData({
      data: shareText,
      success: () => {
        successToast('已复制分享链接')
      },
    })
  } else {
    uni.share({
      provider: method === 'wechat' ? 'weixin' : 'qq',
      scene: method === 'wechat' ? 'WXSceneSession' : '',
      type: 0,
      title: '分享设备',
      summary: shareText,
      success: () => {
        successToast('分享成功')
      },
    })
  }
}

function editPermission(user: any): void {
  uni.navigateTo({
    url: `/pages/devices/share-permission?userId=${user.id}&deviceId=${deviceId.value}`,
  })
}

async function removeUser(user: any): Promise<void> {
  uni.showModal({
    title: '确认移除',
    content: `确定要移除 ${user.username} 对此设备的访问权限吗？`,
    confirmText: '确定',
    cancelText: '取消',
    success: async (res) => {
      if (res.confirm) {
        try {
          await deviceApi.removeSharedUser(deviceId.value, user.id)
          successToast('已移除用户')
          await loadSharedUsers()
        } catch (e) {
          errorToastFromError(e, '移除失败')
        }
      }
    },
  })
}

async function applyPermissions(): Promise<void> {
  try {
    await deviceApi.updateDevicePermissions(deviceId.value, {
      permissions: defaultPermissions.value,
    })
    successToast('权限已更新')
  } catch (e) {
    errorToastFromError(e, '更新权限失败')
  }
}

function goBack(): void {
  uni.navigateBack()
}

onMounted(() => {
  loadDevice()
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
}

.back-btn {
  background: none;
  border: none;
  font-size: 16px;
  color: #007aff;
  padding: 8px;
  cursor: pointer;
}

.header-title {
  font-size: 18px;
  font-weight: bold;
  color: #333;
  flex: 1;
  text-align: center;
}

.content {
  flex: 1;
  overflow-y: auto;
}

.share-container {
  padding: 16px;
}

.section {
  margin-bottom: 24px;
  background: #fff;
  border-radius: 12px;
  padding: 20px;
}

.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.section-title {
  display: block;
  font-size: 18px;
  font-weight: bold;
  color: #333;
  margin-bottom: 16px;
}

.user-count {
  font-size: 14px;
  color: #999;
  background: #f5f5f5;
  padding: 4px 8px;
  border-radius: 4px;
}

/* 邀请码 */
.invite-code-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #f5f5f5;
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 8px;
}

.invite-code {
  font-size: 16px;
  font-weight: bold;
  color: #4361ee;
  font-family: monospace;
}

.copy-btn {
  background: #4361ee;
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 8px 12px;
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 4px;
  cursor: pointer;
}

.copy-btn:active {
  opacity: 0.8;
}

.invite-hint {
  font-size: 12px;
  color: #999;
}

/* 分享方式 */
.share-methods {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

.share-method {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 16px;
  border: 1px solid #eee;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
}

.share-method:active {
  background: #f5f5f5;
  transform: scale(0.95);
}

.share-icon {
  color: #4361ee;
}

.share-method text {
  font-size: 12px;
  color: #666;
}

/* 用户列表 */
.user-list {
  margin-top: 12px;
}

.user-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px;
  border-bottom: 1px solid #f0f0f0;
}

.user-item:last-child {
  border-bottom: none;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
}

.user-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-weight: bold;
  font-size: 16px;
}

.user-details {
  display: flex;
  flex-direction: column;
}

.user-name {
  font-size: 14px;
  font-weight: bold;
  color: #333;
}

.user-email {
  font-size: 12px;
  color: #999;
}

.user-permission {
  font-size: 12px;
  color: #4361ee;
}

.user-actions {
  display: flex;
  gap: 8px;
}

.action-btn {
  background: #f5f5f5;
  border: none;
  border-radius: 6px;
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #4361ee;
}

.action-btn.danger {
  color: #ef4444;
}

.action-btn:active {
  opacity: 0.7;
}

.empty-users {
  text-align: center;
  padding: 20px;
  color: #999;
  font-size: 14px;
}

/* 权限列表 */
.permission-list {
  margin-top: 12px;
}

.permission-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
  border-bottom: 1px solid #f0f0f0;
}

.permission-item:last-child {
  border-bottom: none;
}

.permission-label {
  display: flex;
  flex-direction: column;
}

.permission-name {
  font-size: 14px;
  font-weight: bold;
  color: #333;
}

.permission-desc {
  font-size: 12px;
  color: #999;
  margin-top: 2px;
}

.permission-checkbox {
  width: 20px;
  height: 20px;
  cursor: pointer;
}

/* 底部操作 */
.actions {
  display: flex;
  gap: 12px;
  margin-top: 24px;
  padding: 0 16px 100px;
}

.btn {
  flex: 1;
  padding: 14px;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: bold;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-primary {
  background: #4361ee;
  color: #fff;
}

.btn-primary:active {
  opacity: 0.8;
}

.btn-secondary {
  background: #f5f5f5;
  color: #666;
}

.btn-secondary:active {
  opacity: 0.7;
}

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
}
</style>
