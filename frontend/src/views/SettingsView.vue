<template>
  <div class="settings-page">
    <h2>系统设置</h2>

    <el-row :gutter="20">
      <!-- MQTT 连接信息 -->
      <el-col :span="12">
        <el-card>
          <template #header><span>MQTT 连接信息</span></template>
          <el-form label-width="100px" size="default">
            <el-form-item label="Broker 地址">
              <el-input :model-value="config.mqtt_host" disabled />
            </el-form-item>
            <el-form-item label="端口">
              <el-input :model-value="String(config.mqtt_port)" disabled />
            </el-form-item>
            <el-form-item label="连接状态">
              <el-tag :type="config.mqtt_connected ? 'success' : 'danger'" size="small">
                {{ config.mqtt_connected ? '已连接' : '未连接' }}
              </el-tag>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- LLM 配置 -->
      <el-col :span="12">
        <el-card>
          <template #header><span>LLM 模型配置</span></template>
          <el-form label-width="100px" size="default">
            <el-form-item label="模型提供商">
              <el-input v-model="llmConfig.provider" placeholder="如: openai / local" />
            </el-form-item>
            <el-form-item label="模型名称">
              <el-input v-model="llmConfig.model" placeholder="如: gpt-4o-mini" />
            </el-form-item>
            <el-form-item label="API 地址">
              <el-input v-model="llmConfig.api_url" placeholder="https://api.openai.com/v1" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="saveLlmConfig">保存</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>

    <!-- 用户管理 -->
    <el-card style="margin-top: 20px;">
      <template #header><span>用户管理</span></template>
      <el-table :data="users" stripe style="width: 100%;" size="small">
        <el-table-column prop="username" label="用户名" />
        <el-table-column prop="role" label="角色" width="120" />
        <el-table-column prop="created_at" label="创建时间" width="200">
          <template #default="{ row }">
            {{ row.created_at ? new Date(row.created_at).toLocaleString('zh-CN') : '--' }}
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!users.length" description="暂无用户数据" :image-size="60" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { api } from '@/api'
import { ElMessage } from 'element-plus'

const config = reactive({
  mqtt_host: '--',
  mqtt_port: '--',
  mqtt_connected: false,
})

const llmConfig = reactive({
  provider: '',
  model: '',
  api_url: '',
})

const users = ref([])

async function loadConfig() {
  try {
    const res = await api.getSystemConfig()
    const data = res.data
    if (data.mqtt) {
      config.mqtt_host = data.mqtt.host || '--'
      config.mqtt_port = data.mqtt.port || '--'
      config.mqtt_connected = data.mqtt.connected || false
    }
    if (data.llm) {
      llmConfig.provider = data.llm.provider || ''
      llmConfig.model = data.llm.model || ''
      llmConfig.api_url = data.llm.api_url || ''
    }
    if (data.users) {
      users.value = data.users
    }
  } catch {
    /* 配置加载失败时使用默认值 */
  }
}

async function saveLlmConfig() {
  try {
    await api.updateSystemConfig({ llm: { ...llmConfig } })
    ElMessage.success('LLM 配置已保存')
  } catch {
    ElMessage.error('保存失败')
  }
}

onMounted(() => {
  loadConfig()
})
</script>

<style scoped>
.settings-page h2 {
  margin-top: 0;
  margin-bottom: 20px;
  color: #303133;
}
</style>
