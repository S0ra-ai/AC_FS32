<template>
  <view class="page">
    <scroll-view scroll-y class="content">
      <!-- 遥测数据 -->
      <view class="section">
        <text class="section-title">实时数据</text>
        <view class="telemetry-grid">
          <view class="telemetry-card">
            <text class="tele-icon">🔋</text>
            <text class="tele-value">{{ telemetry.battery || '--' }}%</text>
            <text class="tele-label">电量</text>
          </view>
          <view class="telemetry-card">
            <text class="tele-icon">🌡️</text>
            <text class="tele-value">{{ telemetry.cpuTemp || '--' }}°C</text>
            <text class="tele-label">CPU温度</text>
          </view>
          <view class="telemetry-card">
            <text class="tele-icon">📡</text>
            <text class="tele-value" :class="wsConnected ? 'text-success' : 'text-danger'">
              {{ wsConnected ? '在线' : '离线' }}
            </text>
            <text class="tele-label">连接状态</text>
          </view>
        </view>
      </view>

      <!-- IMU 数据 -->
      <view class="section" v-if="telemetry.imu">
        <text class="section-title">姿态传感器</text>
        <view class="card">
          <view class="imu-row">
            <text class="imu-label">加速度</text>
            <text class="imu-value">X:{{ f(telemetry.imu.ax) }} Y:{{ f(telemetry.imu.ay) }} Z:{{ f(telemetry.imu.az) }}</text>
          </view>
          <view class="imu-row">
            <text class="imu-label">陀螺仪</text>
            <text class="imu-value">X:{{ f(telemetry.imu.gx) }} Y:{{ f(telemetry.imu.gy) }} Z:{{ f(telemetry.imu.gz) }}</text>
          </view>
        </view>
      </view>

      <!-- 控制面板 -->
      <view class="section">
        <text class="section-title">遥控</text>
        <control-pad @command="sendCommand" />
      </view>

      <!-- LED 控制 -->
      <view class="section">
        <text class="section-title">LED</text>
        <view class="led-grid">
          <view class="led-btn" v-for="color in ledColors" :key="color.name"
            :style="{ background: color.hex }" @click="setLed(color.r, color.g, color.b)">
            <text class="led-text">{{ color.name }}</text>
          </view>
          <view class="led-btn led-off" @click="setLed(0, 0, 0)">
            <text class="led-text">关闭</text>
          </view>
        </view>
      </view>

      <!-- 操作按钮 -->
      <view class="section">
        <text class="section-title">操作</text>
        <view class="action-list">
          <button class="action-item" @click="startMapping">🗺️ 开始建图</button>
          <button class="action-item" @click="calibrate">📐 传感器校准</button>
          <button class="action-item danger" @click="emergencyStop">🛑 急停</button>
        </view>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { deviceApi } from '@/api/modules/device'
import { createMonitorWs, type WebSocketManager } from '@/utils/websocket'

const props = defineProps<{ id?: string }>()
const deviceId = ref('')
let monitorWs: WebSocketManager | null = null
const wsConnected = ref(false)

const telemetry = ref<any>({
  battery: null,
  cpuTemp: null,
  imu: null,
})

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
  }
})

onUnmounted(() => {
  monitorWs?.close()
})

function connectWs() {
  monitorWs = createMonitorWs({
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
    },
  })
}

function f(v: number | undefined) {
  return v !== undefined ? v.toFixed(2) : '--'
}

function sendCommand(cmd: { direction: string; speed: number }) {
  deviceApi.sendCommand(deviceId.value, cmd)
}

function setLed(r: number, g: number, b: number) {
  deviceApi.sendCommand(deviceId.value, { type: 'led', r, g, b })
}

function startMapping() {
  deviceApi.sendCommand(deviceId.value, { type: 'mapping', action: 'start' })
  uni.showToast({ title: '建图已启动', icon: 'success' })
}

function calibrate() {
  deviceApi.sendCommand(deviceId.value, { type: 'calibrate' })
  uni.showToast({ title: '校准指令已发送', icon: 'success' })
}

function emergencyStop() {
  deviceApi.sendCommand(deviceId.value, { type: 'emergency_stop' })
  uni.showToast({ title: '急停!', icon: 'none' })
}
</script>

<style scoped>
.page { min-height: 100vh; background: #f5f5f5; }
.content { height: 100vh; }
.section { padding: 24rpx 24rpx 0; }
.section-title { font-size: 30rpx; font-weight: bold; color: #333; margin-bottom: 16rpx; display: block; }
.telemetry-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16rpx; }
.telemetry-card {
  background: #fff; border-radius: 16rpx; padding: 24rpx;
  text-align: center; box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.tele-icon { font-size: 36rpx; display: block; }
.tele-value { font-size: 32rpx; font-weight: bold; margin-top: 8rpx; display: block; }
.tele-label { font-size: 22rpx; color: #999; margin-top: 4rpx; display: block; }
.card {
  background: #fff; border-radius: 16rpx; padding: 24rpx;
  box-shadow: 0 2rpx 12rpx rgba(0,0,0,0.05);
}
.imu-row { display: flex; justify-content: space-between; padding: 12rpx 0; border-bottom: 1rpx solid #f5f5f5; }
.imu-row:last-child { border-bottom: none; }
.imu-label { font-size: 26rpx; color: #666; }
.imu-value { font-size: 24rpx; color: #333; font-family: monospace; }
.led-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 12rpx; }
.led-btn {
  height: 72rpx; border-radius: 12rpx;
  display: flex; align-items: center; justify-content: center;
}
.led-off { background: #e5e7eb; }
.led-text { font-size: 24rpx; color: #fff; font-weight: 500; }
.action-list { display: flex; flex-direction: column; gap: 12rpx; }
.action-item {
  background: #fff; border: none; border-radius: 12rpx;
  height: 80rpx; line-height: 80rpx; font-size: 28rpx;
  text-align: left; padding-left: 24rpx;
}
.action-item.danger { color: #ef4444; }
.text-success { color: #10b981; }
.text-danger { color: #ef4444; }
</style>
