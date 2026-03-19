<template>
  <div class="dashboard-page">
    <h2>仪表盘</h2>

    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-row">
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#67c23a"><CircleCheck /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ onlineCount }}</span>
              <span class="stat-label">在线设备</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" color="#409eff"><Monitor /></el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ totalCount }}</span>
              <span class="stat-label">总设备数</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat-card">
            <el-icon :size="36" :color="systemOk ? '#67c23a' : '#f56c6c'">
              <SuccessFilled v-if="systemOk" />
              <WarningFilled v-else />
            </el-icon>
            <div class="stat-info">
              <span class="stat-value">{{ systemOk ? '正常' : '异常' }}</span>
              <span class="stat-label">系统状态</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 遥测概览 -->
    <el-row :gutter="20" style="margin-top: 20px;">
      <el-col :span="16">
        <el-card>
          <template #header>
            <span>最近遥测摘要</span>
          </template>
          <el-empty v-if="!telemetry.length" description="暂无遥测数据" />
          <div v-else class="telemetry-list">
            <div v-for="item in telemetry" :key="item.device_id" class="telemetry-item">
              <span class="telemetry-name">{{ item.name }}</span>
              <el-tag size="small" :type="item.is_online ? 'success' : 'info'">
                {{ item.is_online ? '在线' : '离线' }}
              </el-tag>
              <span class="telemetry-detail">电池: {{ item.battery ?? '--' }}%</span>
              <span class="telemetry-detail">CPU: {{ item.cpu_temp ?? '--' }}°C</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <template #header>
            <span>快捷操作</span>
          </template>
          <div class="quick-actions">
            <el-button type="danger" :icon="SwitchButton" @click="emergencyStop" style="width: 100%;">
              紧急停止
            </el-button>
            <el-button type="primary" :icon="MapLocation" @click="startMapping" style="width: 100%; margin-top: 12px;">
              开始建图
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useDeviceStore } from '@/stores/device'
import { api } from '@/api'
import { ElMessage } from 'element-plus'
import {
  CircleCheck,
  Monitor,
  SuccessFilled,
  WarningFilled,
  SwitchButton,
  MapLocation,
} from '@element-plus/icons-vue'

const router = useRouter()
const deviceStore = useDeviceStore()
const systemOk = ref(true)
const telemetry = ref([])

const onlineCount = computed(() =>
  deviceStore.devices.filter((d) => d.is_online).length
)
const totalCount = computed(() => deviceStore.devices.length)

onMounted(async () => {
  try {
    await deviceStore.fetchDevices()
    // 用设备列表模拟遥测摘要
    telemetry.value = deviceStore.devices.map((d) => ({
      device_id: d.device_id,
      name: d.name,
      is_online: d.is_online,
      battery: d.battery ?? null,
      cpu_temp: d.cpu_temp ?? null,
    }))
  } catch {
    ElMessage.warning('获取设备数据失败')
  }

  try {
    const res = await api.getSystemStatus()
    systemOk.value = res.data.status === 'ok'
  } catch {
    systemOk.value = false
  }
})

function emergencyStop() {
  ElMessage.warning('已发送紧急停止指令')
  deviceStore.devices
    .filter((d) => d.is_online)
    .forEach((d) => {
      api.sendCommand(d.device_id, { type: 'emergency_stop' }).catch(() => {})
    })
}

function startMapping() {
  router.push('/map')
}
</script>

<style scoped>
.dashboard-page h2 {
  margin-top: 0;
  margin-bottom: 20px;
  color: #303133;
}

.stat-card {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-info {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
}

.telemetry-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.telemetry-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 0;
  border-bottom: 1px solid #f0f0f0;
}

.telemetry-item:last-child {
  border-bottom: none;
}

.telemetry-name {
  font-weight: 500;
  min-width: 100px;
}

.telemetry-detail {
  font-size: 13px;
  color: #606266;
}

.quick-actions {
  display: flex;
  flex-direction: column;
}
</style>
