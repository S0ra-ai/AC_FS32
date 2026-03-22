<template>
  <view class="page">
    <desktop-sidebar />
    <tm-navbar title="设置" :showNavBack="false" />

    <scroll-view scroll-y class="content">
      <!-- 服务器连接 -->
      <view class="section-header">
        <tm-text label="服务器" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
        <tm-cell title="服务器地址" :desc="serverUrl" link @click="editServer" />
        <tm-cell title="连接状态" :showBottomBorder="false">
          <template #desc>
            <tm-text
              :label="system.connected ? '已连接' : '未连接'"
              :color="system.connected ? '#10b981' : '#ef4444'"
              :fontSize="28"
            />
          </template>
        </tm-cell>
      </tm-sheet>

      <!-- MQTT 配置 -->
      <view class="section-header">
        <tm-text label="MQTT" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
        <tm-cell title="Broker" :desc="mqttBroker || '未配置'" />
        <tm-cell title="状态" :desc="mqttStatus" :showBottomBorder="false" />
      </tm-sheet>

      <!-- LLM 配置 -->
      <view class="section-header">
        <tm-text label="AI 模型" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
        <tm-cell title="供应商" :desc="llmConfig.provider || '未设置'" link @click="editLlm('provider')" />
        <tm-cell title="模型" :desc="llmConfig.model || '未设置'" link @click="editLlm('model')" />
        <tm-cell title="API 地址" :desc="llmConfig.api_url || '未设置'" link :showBottomBorder="false" @click="editLlm('api_url')" />
      </tm-sheet>

      <!-- 账户 -->
      <view class="section-header">
        <tm-text label="账户" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
        <tm-cell title="用户名" :desc="auth.currentUser?.username || '未登录'" />
        <tm-cell title="角色" :desc="auth.currentUser?.role || '-'" :showBottomBorder="false" />
      </tm-sheet>

      <!-- 系统管理 -->
      <view class="section-header" v-if="system.connected">
        <view style="display: flex; align-items: center; justify-content: space-between;">
          <tm-text label="系统管理" :fontSize="28" color="#999" />
          <tm-button size="xs" skin="outlined" @click="handleRefresh">刷新</tm-button>
        </view>
      </view>
      <tm-sheet v-if="system.connected" :round="16" :margin="[24,0,24,0]" :padding="[0,0,0,0]">
        <!-- 系统性能 -->
        <tm-cell title="CPU" :link="false">
          <template #right>
            <view style="width: 200rpx;">
              <tm-progress :modelValue="cpuPercent" :color="cpuPercent > 80 ? 'error' : 'primary'" />
            </view>
          </template>
        </tm-cell>
        <tm-cell title="内存" :link="false">
          <template #right>
            <view style="width: 200rpx;">
              <tm-progress :modelValue="memPercent" :color="memPercent > 80 ? 'error' : 'primary'" />
            </view>
          </template>
        </tm-cell>
        <tm-cell title="运行时间" :desc="uptimeText" :link="false" />
        <!-- 子模块列表 -->
        <tm-cell
          v-for="mod in system.modules"
          :key="mod.name"
          :title="mod.name"
          :link="false"
        >
          <template #right>
            <tm-tag
              size="xs"
              :bgColor="mod.status === 'running' ? 'success' : 'error'"
            >{{ mod.status || 'running' }}</tm-tag>
          </template>
        </tm-cell>
        <!-- HAL 设备 -->
        <tm-cell
          v-for="dev in halDeviceList"
          :key="dev.type"
          :title="dev.type"
          :link="false"
          :showBottomBorder="false"
        >
          <template #right>
            <tm-tag
              size="xs"
              :bgColor="dev.status === 'active' ? 'success' : 'warning'"
            >{{ dev.status || 'active' }}</tm-tag>
          </template>
        </tm-cell>
      </tm-sheet>

      <!-- 管理入口 -->
      <template v-if="auth.currentUser?.role === 'admin' || auth.currentUser?.role === 'teacher'">
        <view class="section-header">
          <tm-text label="工作台" :fontSize="28" color="#999" />
        </view>
        <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
          <tm-cell
            v-if="auth.currentUser?.role === 'admin'"
            title="管理后台"
            desc="用户/班级/运动项目管理"
            link
            @click="uni.navigateTo({ url: '/pages/admin/dashboard' })"
          />
          <tm-cell
            title="教师工作台"
            desc="任务发布/成绩管理"
            link
            :showBottomBorder="false"
            @click="uni.navigateTo({ url: '/pages/teacher/dashboard' })"
          />
        </tm-sheet>
      </template>

      <!-- 关于 -->
      <view class="section-header">
        <tm-text label="关于" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]">
        <tm-cell title="版本" desc="v1.0.0" />
        <tm-cell title="项目" desc="AC_FS32" :showBottomBorder="false" />
      </tm-sheet>

      <!-- 登出 -->
      <view class="logout-section">
        <tm-button block skin="outlined" fontColor="#ef4444" @click="handleLogout">退出登录</tm-button>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { getStatusBarHeight } from '@/utils/platform'
import { useAuthStore } from '@/store/auth'
import { useSystemStore } from '@/store/system'
import { setBaseUrl } from '@/api/request'
import { systemApi } from '@/api/modules/system'

const statusBarHeight = getStatusBarHeight()
const auth = useAuthStore()
const system = useSystemStore()
const serverUrl = ref(uni.getStorageSync('api_base_url') || 'http://localhost:8000')
const mqttBroker = ref('')
const mqttStatus = ref('未知')
const llmConfig = ref<any>({})

const cpuPercent = computed(() => {
  return Math.round(system.performance?.cpu_percent ?? system.performance?.cpu ?? 0)
})

const memPercent = computed(() => {
  return Math.round(system.performance?.memory_percent ?? system.performance?.memory ?? 0)
})

const uptimeText = computed(() => {
  const sec = system.performance?.uptime_seconds ?? system.performance?.uptime ?? 0
  if (sec <= 0) return '未知'
  const d = Math.floor(sec / 86400)
  const h = Math.floor((sec % 86400) / 3600)
  const m = Math.floor((sec % 3600) / 60)
  if (d > 0) return `${d}天 ${h}小时 ${m}分钟`
  if (h > 0) return `${h}小时 ${m}分钟`
  return `${m}分钟`
})

const halDeviceList = computed(() => {
  const raw = system.halDevices
  if (Array.isArray(raw)) return raw
  if (raw && typeof raw === 'object') {
    return Object.entries(raw).map(([type, info]: [string, any]) => ({
      type,
      status: typeof info === 'string' ? info : info?.status ?? 'active',
    }))
  }
  return []
})

function handleRefresh() {
  system.fetchAll()
  uni.showToast({ title: '已刷新', icon: 'success' })
}

onMounted(async () => {
  loadConfig()
})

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
        system.fetchAll()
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
.content { height: calc(100vh - 100rpx); }
.section-header { padding: 24rpx 32rpx 12rpx; }
.logout-section { padding: 40rpx 24rpx 0; }

@media screen and (min-width: 768px) {
  .page {
    max-width: 800px;
    margin: 0 auto;
  }
}
</style>
