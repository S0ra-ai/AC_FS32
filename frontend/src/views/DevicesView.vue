<template>
  <div class="devices-page">
    <div class="page-header">
      <h2>设备管理</h2>
      <el-button type="primary" :icon="Plus" @click="dialogVisible = true">
        注册设备
      </el-button>
    </div>

    <el-card>
      <el-table
        :data="deviceStore.devices"
        v-loading="deviceStore.loading"
        stripe
        highlight-current-row
        style="width: 100%"
        @row-click="goToDevice"
      >
        <el-table-column prop="device_id" label="设备ID" width="220" />
        <el-table-column prop="name" label="名称" min-width="120" />
        <el-table-column label="平台类型" width="120">
          <template #default="{ row }">
            {{ platformLabel(row.platform_type) }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_online ? 'success' : 'info'" size="small">
              {{ row.is_online ? '在线' : '离线' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="最后心跳" min-width="180">
          <template #default="{ row }">
            {{ row.last_heartbeat ? formatTime(row.last_heartbeat) : '--' }}
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 注册设备对话框 -->
    <el-dialog v-model="dialogVisible" title="注册新设备" width="480px">
      <el-form ref="regFormRef" :model="regForm" :rules="regRules" label-width="80px">
        <el-form-item label="名称" prop="name">
          <el-input v-model="regForm.name" placeholder="请输入设备名称" />
        </el-form-item>
        <el-form-item label="平台类型" prop="platform_type">
          <el-select v-model="regForm.platform_type" placeholder="请选择" style="width: 100%;">
            <el-option label="测试平台" :value="0" />
            <el-option label="小车" :value="1" />
            <el-option label="小狗" :value="2" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="registering" @click="handleRegister">
          确认注册
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useDeviceStore } from '@/stores/device'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'

const router = useRouter()
const deviceStore = useDeviceStore()

const dialogVisible = ref(false)
const registering = ref(false)
const regFormRef = ref(null)

const regForm = reactive({
  name: '',
  platform_type: 1,
})

const regRules = {
  name: [{ required: true, message: '请输入设备名称', trigger: 'blur' }],
  platform_type: [{ required: true, message: '请选择平台类型', trigger: 'change' }],
}

const platformMap = { 0: '测试平台', 1: '小车', 2: '小狗' }

function platformLabel(type) {
  return platformMap[type] ?? '未知'
}

function formatTime(ts) {
  if (!ts) return '--'
  return new Date(ts).toLocaleString('zh-CN')
}

function goToDevice(row) {
  router.push(`/devices/${row.device_id}`)
}

async function handleRegister() {
  if (!regFormRef.value) return
  await regFormRef.value.validate(async (valid) => {
    if (!valid) return
    registering.value = true
    try {
      await deviceStore.registerDevice({ ...regForm })
      ElMessage.success('设备注册成功')
      dialogVisible.value = false
      regForm.name = ''
      regForm.platform_type = 1
    } catch {
      ElMessage.error('注册失败')
    } finally {
      registering.value = false
    }
  })
}

onMounted(() => {
  deviceStore.fetchDevices()
})
</script>

<style scoped>
.devices-page h2 {
  margin: 0;
  color: #303133;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
</style>
