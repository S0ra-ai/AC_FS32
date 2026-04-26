<template>
  <view class="page">
    <scroll-view scroll-y class="content">
      <!-- 摄像头预览 -->
      <view class="section" v-if="canViewCamera">
        <tm-text label="摄像头" fontSize="30" fontWeight="bold" color="#333" />
        <view class="camera-container">
          <!-- Loading -->
          <view v-if="cameraStatus === 'loading'" class="camera-overlay">
            <tm-text label="📷 连接中..." fontSize="28" color="#999" />
          </view>
          <!-- Error / Disconnected -->
          <view v-else-if="cameraStatus === 'error'" class="camera-overlay">
            <tm-text label="⚠️ 摄像头连接失败" fontSize="28" color="#ef4444" />
            <tm-button size="s" :round="8" bgColor="#4361ee" fontColor="white" style="margin-top: 16rpx;" @click="reconnectCamera">
              重新连接
            </tm-button>
          </view>
          <!-- Live Stream -->
          <image
            v-show="cameraStatus === 'live'"
            :src="cameraUrl"
            mode="aspectFill"
            class="camera-img"
            @error="onCameraError"
            @load="onCameraLoad"
          />
        </view>
      </view>

      <!-- 遥测数据 -->
      <view class="section">
        <tm-text label="实时数据" fontSize="30" fontWeight="bold" color="#333" />
        <view class="tele-grid">
          <tm-sheet :round="16" :padding="[24,24,24,24]" :margin="[8,0,0,0]" :shadow="2" class="tele-card">
            <view class="tele-cell">
              <tm-text label="🔋" :fontSize="36" />
              <tm-text :label="`${telemetry.battery || '--'}%`" :fontSize="32" color="#333" fontWeight="bold" />
              <tm-text label="电量" :fontSize="22" color="#999" />
            </view>
          </tm-sheet>
          <tm-sheet :round="16" :padding="[24,24,24,24]" :margin="[8,0,0,0]" :shadow="2" class="tele-card">
            <view class="tele-cell">
              <tm-text label="🌡️" :fontSize="36" />
              <tm-text :label="`${telemetry.cpuTemp || '--'}°C`" :fontSize="32" color="#333" fontWeight="bold" />
              <tm-text label="CPU温度" :fontSize="22" color="#999" />
            </view>
          </tm-sheet>
          <tm-sheet :round="16" :padding="[24,24,24,24]" :margin="[8,0,0,0]" :shadow="2" class="tele-card">
            <view class="tele-cell">
              <tm-text label="📡" :fontSize="36" />
              <tm-tag size="s" :bgColor="wsConnected ? 'success' : 'error'">{{ wsConnected ? '在线' : '离线' }}</tm-tag>
              <tm-text label="连接状态" :fontSize="22" color="#999" />
            </view>
          </tm-sheet>
        </view>
      </view>

      <!-- IMU 数据 -->
      <view class="section" v-if="telemetry.imu">
        <tm-text label="姿态传感器" fontSize="30" fontWeight="bold" color="#333" />
        <tm-sheet :round="16" :padding="[24,24,24,24]" :margin="[8,0,0,0]" :shadow="2">
          <view class="imu-row">
            <tm-text label="加速度" :fontSize="26" color="#666" />
            <tm-text :label="`X:${f(telemetry.imu.ax)} Y:${f(telemetry.imu.ay)} Z:${f(telemetry.imu.az)}`" :fontSize="24" color="#333" />
          </view>
          <view class="imu-divider" />
          <view class="imu-row">
            <tm-text label="陀螺仪" :fontSize="26" color="#666" />
            <tm-text :label="`X:${f(telemetry.imu.gx)} Y:${f(telemetry.imu.gy)} Z:${f(telemetry.imu.gz)}`" :fontSize="24" color="#333" />
          </view>
        </tm-sheet>
      </view>

      <!-- 最近动作结果 -->
      <view class="section" v-if="lastActionResult">
        <tm-text label="最近指令" fontSize="30" fontWeight="bold" color="#333" />
        <tm-sheet :round="16" :padding="[24,24,24,24]" :margin="[8,0,0,0]" :shadow="2">
          <view class="action-result-row">
            <tm-text :label="lastActionResult.op || lastActionResult.command_id || '动作结果'" :fontSize="26" color="#333" />
            <tm-tag size="s" :bgColor="actionStatusColor(lastActionResult.status)">
              {{ actionStatusText(lastActionResult.status) }}
            </tm-tag>
          </view>
          <tm-text
            v-if="lastActionResult.message"
            :label="lastActionResult.message"
            :fontSize="24"
            color="#666"
          />
          <tm-text
            v-if="lastActionResult.command_id"
            :label="`ID: ${lastActionResult.command_id}`"
            :fontSize="22"
            color="#999"
          />
        </tm-sheet>
      </view>

      <!-- 控制面板 -->
      <view class="section">
        <tm-text label="遥控" fontSize="30" fontWeight="bold" color="#333" />
        <view style="margin-top: 8rpx;">
          <control-pad @command="sendCommand" />
        </view>
      </view>

      <!-- LED 控制 -->
      <view class="section">
        <tm-text label="LED" fontSize="30" fontWeight="bold" color="#333" />
        <view class="led-grid">
          <tm-button
            v-for="color in ledColors" :key="color.name"
            :bgColor="color.hex" fontColor="white"
            size="n" :round="12"
            @click="setLed(color.r, color.g, color.b)"
          >{{ color.name }}</tm-button>
          <tm-button
            bgColor="#e5e7eb" fontColor="#666"
            size="n" :round="12"
            @click="setLed(0, 0, 0)"
          >关闭</tm-button>
        </view>
      </view>

      <!-- 操作按钮 -->
      <view class="section">
        <tm-text label="操作" fontSize="30" fontWeight="bold" color="#333" />
        <tm-sheet :round="16" :padding="[0,0,0,0]" :margin="[8,0,0,0]" :shadow="2">
          <tm-cell title="🗺️ 开始建图" :showBottomBorder="true" @click="startMapping" />
          <tm-cell title="📐 传感器校准" :showBottomBorder="false" @click="calibrate" />
        </tm-sheet>
        <view style="margin-top: 16rpx;">
          <tm-button block bgColor="red" fontColor="white" :round="12" @click="emergencyStop">🛑 急停</tm-button>
        </view>
      </view>

      <!-- 遥测历史 -->
      <view class="section" v-if="telemetryHistory.length > 0">
        <tm-text label="遥测历史" :fontSize="30" _style="font-weight: bold; margin-bottom: 16rpx;" />
        <tm-sheet :round="16" :padding="[0,0,0,0]">
          <tm-cell
            v-for="(item, idx) in telemetryHistory"
            :key="idx"
            :title="item.time"
            :link="false"
            :showBottomBorder="idx < telemetryHistory.length - 1"
          >
            <template #right>
              <view style="display: flex; gap: 24rpx;">
                <tm-text v-if="item.battery !== null" :label="'🔋' + item.battery + '%'" :fontSize="24" color="#666" />
                <tm-text v-if="item.cpuTemp !== null" :label="'🌡️' + item.cpuTemp + '°C'" :fontSize="24" color="#666" />
              </view>
            </template>
          </tm-cell>
        </tm-sheet>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { deviceApi } from '@/api/modules/device'
import { createDeviceWs, type WebSocketManager } from '@/utils/websocket'
import { useAuthStore } from '@/store/auth'

const props = defineProps<{ id?: string }>()
const deviceId = ref('')
let monitorWs: WebSocketManager | null = null
const wsConnected = ref(false)

// Camera state
const authStore = useAuthStore()
const cameraStatus = ref<'loading' | 'live' | 'error'>('loading')
const cameraUrl = ref('')
let cameraRetryTimer: ReturnType<typeof setTimeout> | null = null

const canViewCamera = computed(() => {
  const role = authStore.currentUser?.role || ''
  return ['admin', 'teacher', 'viewer', 'operator'].includes(role)
})

const telemetry = ref<any>({
  battery: null,
  cpuTemp: null,
  imu: null,
})

const telemetryHistory = ref<Array<{time: string, battery: number|null, cpuTemp: number|null}>>([])
const lastActionResult = ref<any>(null)

const ledColors = [
  { name: '红', hex: '#ef4444', r: 255, g: 0, b: 0 },
  { name: '绿', hex: '#10b981', r: 0, g: 255, b: 0 },
  { name: '蓝', hex: '#4361ee', r: 0, g: 0, b: 255 },
  { name: '白', hex: '#e5e7eb', r: 255, g: 255, b: 255 },
]

onMounted(() => {
  // 获取页面参数
  const pages = getCurrentPages()
  const currentPage = pages[pages.length - 1] as any
  deviceId.value = currentPage?.options?.id || props.id || ''

  if (deviceId.value) {
    connectWs()
    if (canViewCamera.value) {
      initCameraStream()
    }
  }
})

onUnmounted(() => {
  monitorWs?.close()
  if (cameraRetryTimer) clearTimeout(cameraRetryTimer)
})

function initCameraStream() {
  cameraStatus.value = 'loading'
  cameraUrl.value = deviceApi.getCameraStreamUrl(deviceId.value)
}

function onCameraLoad() {
  cameraStatus.value = 'live'
  if (cameraRetryTimer) {
    clearTimeout(cameraRetryTimer)
    cameraRetryTimer = null
  }
}

function onCameraError() {
  cameraStatus.value = 'error'
  // 自动重试一次，3 秒后刷新 URL
  if (!cameraRetryTimer) {
    cameraRetryTimer = setTimeout(() => {
      reconnectCamera()
    }, 3000)
  }
}

function reconnectCamera() {
  if (cameraRetryTimer) {
    clearTimeout(cameraRetryTimer)
    cameraRetryTimer = null
  }
  cameraUrl.value = deviceApi.getCameraStreamUrl(deviceId.value)
  cameraStatus.value = 'loading'
}

function connectWs() {
  monitorWs = createDeviceWs(deviceId.value, {
    onConnect: () => { wsConnected.value = true },
    onClose: () => { wsConnected.value = false },
    onMessage: (msg) => {
      if (msg.type === 'system_data') {
        if (msg.performance) {
          telemetry.value.cpuTemp = msg.performance.cpu_temp
        }
      }
      if (msg.type === 'event') {
        const d = msg.data
        if (d?.battery !== undefined) telemetry.value.battery = d.battery
        if (d?.imu) telemetry.value.imu = d.imu
      }
      if (msg.type === 'action_result') {
        lastActionResult.value = msg.data || msg
      }

      // Add to history
      const now = new Date()
      const timeStr = `${now.getHours().toString().padStart(2,'0')}:${now.getMinutes().toString().padStart(2,'0')}:${now.getSeconds().toString().padStart(2,'0')}`
      telemetryHistory.value.unshift({
        time: timeStr,
        battery: telemetry.value.battery,
        cpuTemp: telemetry.value.cpuTemp
      })
      if (telemetryHistory.value.length > 20) {
        telemetryHistory.value.pop()
      }
    },
  })
}

function f(v: number | undefined) {
  return v !== undefined ? v.toFixed(2) : '--'
}

function sendCommand(cmd: { direction: string; speed: number }) {
  deviceApi.sendDriveCommand(deviceId.value, cmd.direction, cmd.speed)
}

function setLed(r: number, g: number, b: number) {
  deviceApi.setRgb(deviceId.value, r, g, b)
}

function startMapping() {
  deviceApi.startMapping(deviceId.value)
  uni.showToast({ title: '建图指令已发送', icon: 'success' })
}

function calibrate() {
  deviceApi.calibrateImu(deviceId.value)
  uni.showToast({ title: '校准指令已发送', icon: 'success' })
}

function emergencyStop() {
  deviceApi.stopMovement(deviceId.value, true)
  uni.showToast({ title: '急停!', icon: 'none' })
}

function actionStatusText(status: string) {
  const textMap: Record<string, string> = {
    accepted: '已受理',
    running: '执行中',
    succeeded: '已完成',
    failed: '失败',
    rejected: '已拒绝',
    timeout: '超时',
    aborted: '已中止',
  }
  return textMap[status] || status || '未知'
}

function actionStatusColor(status: string) {
  if (status === 'succeeded') return 'success'
  if (status === 'running' || status === 'accepted') return 'primary'
  if (status === 'failed' || status === 'rejected' || status === 'timeout' || status === 'aborted') return 'error'
  return 'grey'
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.content { height: 100vh; }
.section { padding: 24rpx 24rpx 0; }
.tele-grid { display: flex; gap: 12rpx; }
.tele-card { flex: 1; }
.tele-cell { display: flex; flex-direction: column; align-items: center; gap: 6rpx; }
.imu-row { display: flex; justify-content: space-between; align-items: center; padding: 12rpx 0; }
.imu-divider { height: 1rpx; background: #f0f0f0; }
.led-grid { display: flex; gap: 12rpx; margin-top: 8rpx; }
.action-result-row { display: flex; justify-content: space-between; align-items: center; gap: 16rpx; margin-bottom: 12rpx; }

/* Camera preview */
.camera-container {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #1a1a2e;
  border-radius: 20rpx;
  overflow: hidden;
  box-shadow: 0 4rpx 20rpx rgba(0, 0, 0, 0.15);
}
.camera-img {
  width: 100%;
  height: 100%;
}
.camera-overlay {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.6);
  border-radius: 20rpx;
}
</style>
