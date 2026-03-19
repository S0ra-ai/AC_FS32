<template>
  <div class="map-page">
    <h2>地图管理</h2>

    <el-row :gutter="20">
      <!-- 地图显示区 -->
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>实时地图</span>
              <div class="map-toolbar">
                <el-select
                  v-model="selectedDevice"
                  placeholder="选择设备"
                  size="small"
                  style="width: 180px;"
                  clearable
                >
                  <el-option
                    v-for="d in onlineDevices"
                    :key="d.device_id"
                    :label="d.name"
                    :value="d.device_id"
                  />
                </el-select>
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!selectedDevice || mapping"
                  @click="startMapping"
                >
                  开始建图
                </el-button>
                <el-button
                  type="danger"
                  size="small"
                  :disabled="!mapping"
                  @click="stopMapping"
                >
                  停止建图
                </el-button>
              </div>
            </div>
          </template>
          <div class="map-canvas">
            <img
              v-if="mapImageUrl"
              :src="mapImageUrl"
              alt="地图"
              class="map-image"
            />
            <el-empty v-else description="暂无地图数据，请选择设备并开始建图" />
          </div>
        </el-card>
      </el-col>

      <!-- 已保存地图列表 -->
      <el-col :span="8">
        <el-card>
          <template #header><span>已保存地图</span></template>
          <el-table :data="savedMaps" stripe size="small" style="width: 100%;">
            <el-table-column prop="name" label="名称" />
            <el-table-column prop="created_at" label="创建时间" width="150">
              <template #default="{ row }">
                {{ new Date(row.created_at).toLocaleDateString('zh-CN') }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="80">
              <template #default="{ row }">
                <el-button type="primary" link size="small" @click="loadMap(row)">
                  查看
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!savedMaps.length" description="暂无已保存地图" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useDeviceStore } from '@/stores/device'
import { api } from '@/api'
import { ElMessage } from 'element-plus'

const deviceStore = useDeviceStore()

const selectedDevice = ref('')
const mapping = ref(false)
const mapImageUrl = ref('')
const savedMaps = ref([])

const onlineDevices = computed(() =>
  deviceStore.devices.filter((d) => d.is_online)
)

async function startMapping() {
  if (!selectedDevice.value) return
  try {
    await api.sendCommand(selectedDevice.value, { type: 'start_mapping' })
    mapping.value = true
    ElMessage.success('建图已开始')
    // 定时刷新地图图片
    refreshMapImage()
  } catch {
    ElMessage.error('建图启动失败')
  }
}

async function stopMapping() {
  if (!selectedDevice.value) return
  try {
    await api.sendCommand(selectedDevice.value, { type: 'stop_mapping' })
    mapping.value = false
    ElMessage.success('建图已停止')
  } catch {
    ElMessage.error('建图停止失败')
  }
}

function refreshMapImage() {
  if (!selectedDevice.value) return
  mapImageUrl.value = `/api/devices/${selectedDevice.value}/map?t=${Date.now()}`
}

function loadMap(map) {
  mapImageUrl.value = `/api/maps/${map.id}/image?t=${Date.now()}`
}

onMounted(async () => {
  await deviceStore.fetchDevices()
  // 加载已保存的地图列表（如果 API 存在）
  try {
    const res = await api.getSystemStatus()
    if (res.data.maps) savedMaps.value = res.data.maps
  } catch { /* 暂无地图 API */ }
})
</script>

<style scoped>
.map-page h2 {
  margin-top: 0;
  margin-bottom: 20px;
  color: #303133;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.map-toolbar {
  display: flex;
  gap: 8px;
  align-items: center;
}

.map-canvas {
  min-height: 450px;
  border: 2px dashed #dcdfe6;
  border-radius: 8px;
  display: flex;
  justify-content: center;
  align-items: center;
  background-color: #fafafa;
  overflow: hidden;
}

.map-image {
  max-width: 100%;
  max-height: 450px;
  object-fit: contain;
}
</style>
