<template>
  <div class="device-detail-page" v-loading="deviceStore.loading">
    <div class="page-header">
      <el-page-header @back="router.push('/devices')">
        <template #content>
          <span>{{ device?.name ?? '设备详情' }}</span>
        </template>
      </el-page-header>
    </div>

    <template v-if="device">
      <!-- 设备信息 -->
      <el-row :gutter="20">
        <el-col :span="12">
          <el-card>
            <template #header><span>设备信息</span></template>
            <el-descriptions :column="1" border>
              <el-descriptions-item label="设备ID">{{ device.device_id }}</el-descriptions-item>
              <el-descriptions-item label="名称">{{ device.name }}</el-descriptions-item>
              <el-descriptions-item label="平台类型">
                {{ platformLabel(device.platform_type) }}
              </el-descriptions-item>
              <el-descriptions-item label="状态">
                <el-tag :type="device.is_online ? 'success' : 'info'" size="small">
                  {{ device.is_online ? '在线' : '离线' }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="最后心跳">
                {{ device.last_heartbeat ? new Date(device.last_heartbeat).toLocaleString('zh-CN') : '--' }}
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>

        <!-- 实时遥测 -->
        <el-col :span="12">
          <el-card>
            <template #header>
              <div class="card-header">
                <span>实时遥测</span>
                <el-tag :type="wsConnected ? 'success' : 'danger'" size="small">
                  {{ wsConnected ? '已连接' : '未连接' }}
                </el-tag>
              </div>
            </template>
            <el-descriptions :column="1" border>
              <el-descriptions-item label="电池电压">
                {{ telemetry.battery != null ? telemetry.battery + ' mV' : '--' }}
              </el-descriptions-item>
              <el-descriptions-item label="CPU 温度">
                {{ telemetry.cpu_temp != null ? telemetry.cpu_temp + ' °C' : '--' }}
              </el-descriptions-item>
              <el-descriptions-item label="IMU (加速度)">
                {{ telemetry.imu ? `X:${telemetry.imu.ax} Y:${telemetry.imu.ay} Z:${telemetry.imu.az}` : '--' }}
              </el-descriptions-item>
              <el-descriptions-item label="IMU (陀螺仪)">
                {{ telemetry.imu ? `X:${telemetry.imu.gx} Y:${telemetry.imu.gy} Z:${telemetry.imu.gz}` : '--' }}
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
      </el-row>

      <!-- 控制面板 -->
      <el-row :gutter="20" style="margin-top: 20px;">
        <el-col :span="12">
          <el-card>
            <template #header><span>运动控制</span></template>
            <ControlPad :device-id="id" />
          </el-card>
        </el-col>

        <el-col :span="12">
          <el-card>
            <template #header><span>外设控制</span></template>
            <div class="peripheral-controls">
              <div class="control-group">
                <span class="control-label">LED 颜色</span>
                <el-color-picker v-model="ledColor" @change="setLedColor" />
              </div>
              <el-divider />
              <div class="action-buttons">
                <el-button type="primary" @click="sendAction('start_mapping')">
                  开始建图
                </el-button>
                <el-button type="warning" @click="sendAction('stop_mapping')">
                  停止建图
                </el-button>
                <el-button @click="sendAction('calibrate')">
                  校准传感器
                </el-button>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { useDeviceStore } from '@/stores/device'
import { api } from '@/api'
import { ElMessage } from 'element-plus'
import ControlPad from '@/components/ControlPad.vue'

const props = defineProps({ id: String })

const router = useRouter()
const deviceStore = useDeviceStore()

const device = ref(null)
const wsConnected = ref(false)
const ledColor = ref('#409eff')
let ws = null

const telemetry = reactive({
  battery: null,
  cpu_temp: null,
  imu: null,
})

const platformMap = { 0: '测试平台', 1: '小车', 2: '小狗' }
function platformLabel(type) {
  return platformMap[type] ?? '未知'
}

function connectWebSocket() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  ws = new WebSocket(`${protocol}//${location.host}/ws/devices/${props.id}/telemetry`)

  ws.onopen = () => {
    wsConnected.value = true
  }

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      if (data.battery != null) telemetry.battery = data.battery
      if (data.cpu_temp != null) telemetry.cpu_temp = data.cpu_temp
      if (data.imu) telemetry.imu = data.imu
    } catch { /* ignore malformed messages */ }
  }

  ws.onclose = () => {
    wsConnected.value = false
  }

  ws.onerror = () => {
    wsConnected.value = false
  }
}

async function sendAction(action) {
  try {
    await api.sendCommand(props.id, { type: action })
    ElMessage.success(`已发送: ${action}`)
  } catch {
    ElMessage.error('指令发送失败')
  }
}

function setLedColor(color) {
  if (!color) return
  const r = parseInt(color.slice(1, 3), 16)
  const g = parseInt(color.slice(3, 5), 16)
  const b = parseInt(color.slice(5, 7), 16)
  api.sendCommand(props.id, { type: 'set_rgb', params: { r, g, b } }).catch(() => {
    ElMessage.error('LED 设置失败')
  })
}

onMounted(async () => {
  try {
    await deviceStore.fetchDevice(props.id)
    device.value = deviceStore.currentDevice
  } catch {
    ElMessage.error('获取设备信息失败')
  }
  connectWebSocket()
})

onBeforeUnmount(() => {
  if (ws) ws.close()
})
</script>

<style scoped>
.device-detail-page h2 {
  margin: 0;
}

.page-header {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.peripheral-controls {
  display: flex;
  flex-direction: column;
}

.control-group {
  display: flex;
  align-items: center;
  gap: 12px;
}

.control-label {
  font-size: 14px;
  color: #606266;
}

.action-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
</style>
