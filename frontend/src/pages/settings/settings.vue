<template>
  <view class="page">
    <view class="header" :style="{ paddingTop: statusBarHeight + 'px' }">
      <view class="header-content">
        <text class="page-title">设置</text>
      </view>
    </view>

    <scroll-view scroll-y class="content">
      <!-- 服务器连接 -->
      <view class="section">
        <text class="section-title">服务器</text>
        <view class="card">
          <view class="setting-item" @click="editServer">
            <text class="setting-label">服务器地址</text>
            <text class="setting-value">{{ serverUrl }}</text>
          </view>
          <view class="setting-item">
            <text class="setting-label">连接状态</text>
            <text class="setting-value" :class="connected ? 'text-success' : 'text-danger'">
              {{ connected ? '已连接' : '未连接' }}
            </text>
          </view>
        </view>
      </view>

      <!-- MQTT 配置 -->
      <view class="section">
        <text class="section-title">MQTT</text>
        <view class="card">
          <view class="setting-item">
            <text class="setting-label">Broker</text>
            <text class="setting-value text-muted">{{ mqttBroker || '未配置' }}</text>
          </view>
          <view class="setting-item">
            <text class="setting-label">状态</text>
            <text class="setting-value text-muted">{{ mqttStatus }}</text>
          </view>
        </view>
      </view>

      <!-- LLM 配置 -->
      <view class="section">
        <text class="section-title">AI 模型</text>
        <view class="card">
          <view class="setting-item" @click="editLlm('provider')">
            <text class="setting-label">供应商</text>
            <text class="setting-value">{{ llmConfig.provider || '未设置' }}</text>
          </view>
          <view class="setting-item" @click="editLlm('model')">
            <text class="setting-label">模型</text>
            <text class="setting-value">{{ llmConfig.model || '未设置' }}</text>
          </view>
          <view class="setting-item" @click="editLlm('api_url')">
            <text class="setting-label">API 地址</text>
            <text class="setting-value">{{ llmConfig.api_url || '未设置' }}</text>
          </view>
        </view>
      </view>

      <!-- 账户 -->
      <view class="section">
        <text class="section-title">账户</text>
        <view class="card">
          <view class="setting-item">
            <text class="setting-label">用户名</text>
            <text class="setting-value">{{ auth.currentUser?.username || '未登录' }}</text>
          </view>
          <view class="setting-item">
            <text class="setting-label">角色</text>
            <text class="setting-value">{{ auth.currentUser?.role || '-' }}</text>
          </view>
        </view>
      </view>

      <!-- 关于 -->
      <view class="section">
        <text class="section-title">关于</text>
        <view class="card">
          <view class="setting-item">
            <text class="setting-label">版本</text>
            <text class="setting-value">v1.0.0</text>
          </view>
          <view class="setting-item">
            <text class="setting-label">项目</text>
            <text class="setting-value">AC_FS32</text>
          </view>
        </view>
      </view>

      <!-- 登出 -->
      <view class="section">
        <button class="logout-btn" @click="handleLogout">退出登录</button>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { useAuthStore } from '@/store/auth'
import { setBaseUrl } from '@/api/request'
import { systemApi } from '@/api/modules/system'

const statusBarHeight = getStatusBarHeight()
const auth = useAuthStore()
const serverUrl = ref(uni.getStorageSync('api_base_url') || 'http://localhost:9090')
const connected = ref(false)
const mqttBroker = ref('')
const mqttStatus = ref('未知')
const llmConfig = ref<any>({})

onMounted(async () => {
  checkConnection()
  loadConfig()
})

async function checkConnection() {
  try {
    await systemApi.getPerformance()
    connected.value = true
  } catch (_) {
    connected.value = false
  }
}

async function loadConfig() {
  try {
    const config = await systemApi.getConfig()
    if (config?.mqtt) {
      mqttBroker.value = config.mqtt.broker || ''
      mqttStatus.value = config.mqtt.connected ? '已连接' : '已断开'
    }
    if (config?.llm) {
      llmConfig.value = config.llm
    }
  } catch (_) {}
}

function editServer() {
  uni.showModal({
    title: '服务器地址',
    editable: true,
    placeholderText: 'http://192.168.x.x:9090',
    content: serverUrl.value,
    success: (res) => {
      if (res.confirm && res.content) {
        serverUrl.value = res.content
        setBaseUrl(res.content)
        checkConnection()
        uni.showToast({ title: '已保存', icon: 'success' })
      }
    },
  })
}

function editLlm(field: string) {
  const labels: Record<string, string> = { provider: '供应商', model: '模型', api_url: 'API 地址' }
  uni.showModal({
    title: labels[field] || field,
    editable: true,
    content: llmConfig.value[field] || '',
    success: async (res) => {
      if (res.confirm) {
        llmConfig.value[field] = res.content
        try {
          await systemApi.updateConfig({ llm: llmConfig.value })
          uni.showToast({ title: '已保存', icon: 'success' })
        } catch (_) {
          uni.showToast({ title: '保存失败', icon: 'none' })
        }
      }
    },
  })
}

function handleLogout() {
  uni.showModal({
    title: '退出登录',
    content: '确认退出当前账户？',
    success: (res) => {
      if (res.confirm) auth.logout()
    },
  })
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.header { background: #fff; border-bottom: 1rpx solid #eee; }
.header-content { padding: 24rpx 32rpx; }
.page-title { font-size: 36rpx; font-weight: bold; color: #1a1d23; }
.content { height: calc(100vh - 160rpx); }
.section { padding: 24rpx 24rpx 0; }
.section-title { font-size: 28rpx; font-weight: 600; color: #999; margin-bottom: 12rpx; display: block; }
.card {
  background: #fff; border-radius: 16rpx; overflow: hidden;
  box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.setting-item {
  display: flex; justify-content: space-between; align-items: center;
  padding: 28rpx 24rpx; border-bottom: 1rpx solid #f5f5f5;
}
.setting-item:last-child { border-bottom: none; }
.setting-label { font-size: 28rpx; color: #333; }
.setting-value { font-size: 28rpx; color: #666; max-width: 60%; text-align: right; }
.text-success { color: #10b981; }
.text-danger { color: #ef4444; }
.text-muted { color: #999; }
.logout-btn {
  width: 100%; height: 88rpx; background: #fff;
  color: #ef4444; font-size: 30rpx; font-weight: 500;
  border: none; border-radius: 16rpx; line-height: 88rpx;
}
</style>
