<template>
  <div class="device-bind-page">
    <div v-if="loading" class="loading-state">
      <div class="spinner-pulse"></div>
      <p>正在获取您的设备状态...</p>
    </div>

    <div v-else-if="loadError" class="feedback-card warning-card">
      <h3>设备接口暂时不可用</h3>
      <p>{{ loadError }}</p>
      <button class="btn-secondary" @click="fetchDevices">重新获取</button>
    </div>

    <div v-else-if="!hasBoundDevice" class="bind-section">
      <div class="bind-card">
        <div class="bind-icon">🐶</div>
        <div class="bind-header">
          <h2>绑定你的 PuppyFit 设备</h2>
          <p>当前 v4.0 接口使用设备编号绑定，设备名称和在线状态由后端返回。</p>
        </div>

        <div class="bind-form">
          <div class="form-group">
            <label>设备编号 *</label>
            <input
              v-model="form.device_id"
              type="text"
              placeholder="例如：puppy_001 或设备底部编号"
            />
          </div>

          <p class="field-hint">如果绑定失败，通常表示后端尚未注册该设备，或当前账号暂无绑定权限。</p>

          <button
            class="btn-bind"
            @click="bindDevice"
            :disabled="binding || !form.device_id.trim()"
          >
            {{ binding ? '绑定中...' : '立即绑定' }}
          </button>
        </div>
      </div>
    </div>

    <div v-else class="devices-section">
      <div class="section-header">
        <div>
          <h2>我的设备</h2>
          <p class="section-tip">设备列表已切换为 v4.0 文档中的 `/api/device/my-devices`。</p>
        </div>
        <button class="btn-add-device" @click="showBindForm = true">+ 添加设备</button>
      </div>

      <div class="devices-grid">
        <div v-for="device in devices" :key="device.device_id" class="device-card">
          <div class="device-status" :class="isDeviceOnline(device) ? 'online' : 'offline'">
            {{ isDeviceOnline(device) ? '在线' : '离线' }}
          </div>
          <div class="device-icon">🐾</div>
          <h3>{{ device.device_name || device.device_id }}</h3>
          <div class="device-id">ID: {{ device.device_id }}</div>
          <div class="device-meta">
            <div class="meta-item" v-if="device.battery !== null && device.battery !== undefined">
              <span class="meta-icon">🔋</span>
              <span>{{ device.battery }}%</span>
            </div>
            <div class="meta-item" v-if="device.ip">
              <span class="meta-icon">🌐</span>
              <span>{{ device.ip }}</span>
            </div>
            <div class="meta-item" v-if="device.firmware || device.firmware_version">
              <span class="meta-icon">📦</span>
              <span>{{ device.firmware || `v${device.firmware_version}` }}</span>
            </div>
          </div>
          <div class="device-heartbeat" v-if="device.last_heartbeat">
            最近心跳：{{ formatTime(device.last_heartbeat) }}
          </div>
        </div>
      </div>

      <div v-if="showBindForm" class="modal-overlay" @click="showBindForm = false">
        <div class="modal-content" @click.stop>
          <div class="modal-header">
            <h3>添加新设备</h3>
            <button class="close-btn" @click="showBindForm = false">×</button>
          </div>

          <div class="bind-form">
            <div class="form-group">
              <label>设备编号 *</label>
              <input v-model="form.device_id" type="text" placeholder="例如：puppy_002" />
            </div>
            <p class="field-hint">当前前端已按 v4.0 文档发送 `device_id` 绑定请求。</p>
            <button
              class="btn-bind"
              @click="bindDevice"
              :disabled="binding || !form.device_id.trim()"
            >
              {{ binding ? '绑定中...' : '绑定设备' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getMyDevices, bindMyDevice } from '../../api/v4Api'

const emit = defineEmits(['done'])

const devices = ref([])
const hasBoundDevice = ref(false)
const loading = ref(true)
const binding = ref(false)
const showBindForm = ref(false)
const loadError = ref('')

const form = ref({
  device_id: ''
})

const fetchDevices = async () => {
  loading.value = true
  loadError.value = ''

  try {
    const res = await getMyDevices()
    if (res.code === 200) {
      devices.value = res.data || []
      hasBoundDevice.value = devices.value.length > 0
      emit('done', devices.value)
    } else {
      loadError.value = res.message || '获取设备列表失败'
    }
  } catch (err) {
    loadError.value = err.message || '获取设备列表失败'
  } finally {
    loading.value = false
  }
}

const bindDevice = async () => {
  const deviceId = form.value.device_id.trim()
  if (!deviceId) {
    alert('请输入设备编号')
    return
  }

  binding.value = true
  try {
    const res = await bindMyDevice(deviceId)
    if (res.code === 200) {
      alert('设备绑定请求已提交成功')
      form.value.device_id = ''
      showBindForm.value = false
      await fetchDevices()
    } else {
      alert(res.message || '绑定失败')
    }
  } catch (err) {
    alert(err.message || '绑定失败，请稍后重试')
  } finally {
    binding.value = false
  }
}

const getDeviceStatus = (device) => device?.online_status || device?.status || 'offline'

const isDeviceOnline = (device) => getDeviceStatus(device) === 'online'

const formatTime = (ts) => {
  if (!ts) return '-'
  const d = new Date(ts)
  return Number.isNaN(d.getTime()) ? ts : d.toLocaleString('zh-CN')
}

onMounted(fetchDevices)
</script>

<style scoped>
.device-bind-page {
  width: 100%;
}

.loading-state,
.feedback-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 56px 20px;
  color: #7f8c8d;
  text-align: center;
}

.feedback-card {
  background: #fff;
  border-radius: 20px;
  gap: 12px;
}

.warning-card {
  background: #fffbef;
  color: #d97706;
}

.spinner-pulse {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, #fff0f0 0%, #ffe0e0 100%);
  margin-bottom: 24px;
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 16px rgba(255, 107, 107, 0.1);
  animation: float 2s ease-in-out infinite;
}

.spinner-pulse::before {
  content: '🐾';
  font-size: 24px;
  animation: pulse-icon 1.5s ease-in-out infinite;
}

@keyframes float {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-8px); }
}

@keyframes pulse-icon {
  0%, 100% { opacity: 0.6; transform: scale(0.9); }
  50% { opacity: 1; transform: scale(1.1); }
}

.bind-card {
  background: transparent;
  padding: 40px 32px;
  text-align: center;
}

.bind-icon {
  font-size: 64px;
  margin-bottom: 16px;
}

.bind-header h2 {
  font-size: 22px;
  font-weight: 800;
  color: #2c3e50;
  margin-bottom: 8px;
}

.bind-header p,
.section-tip,
.field-hint {
  color: #7f8c8d;
  font-size: 14px;
  line-height: 1.6;
}

.bind-form {
  text-align: left;
  margin-top: 28px;
}

.form-group {
  margin-bottom: 16px;
}

.form-group label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: #7f8c8d;
  margin-bottom: 6px;
  padding-left: 4px;
}

.form-group input {
  width: 100%;
  padding: 14px 16px;
  background: #F1F5F9;
  border: 1px solid transparent;
  border-radius: 14px;
  font-size: 15px;
  color: #2c3e50;
  font-weight: 500;
  box-sizing: border-box;
  transition: all 0.3s;
  outline: none;
}

.form-group input:focus {
  background: white;
  border-color: #ff6b6b;
  box-shadow: 0 4px 20px rgba(255, 107, 107, 0.1);
}

.btn-bind,
.btn-secondary,
.btn-add-device {
  border: none;
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.18, 0.89, 0.32, 1.28);
}

.btn-bind {
  width: 100%;
  padding: 16px;
  background: #ff6b6b;
  color: white;
  border-radius: 16px;
  font-size: 16px;
  font-weight: 700;
  margin-top: 12px;
  box-shadow: 0 8px 24px rgba(255, 107, 107, 0.3);
}

.btn-bind:active:not(:disabled) {
  transform: scale(0.97);
  box-shadow: 0 4px 12px rgba(255, 107, 107, 0.2);
}

.btn-bind:disabled {
  opacity: 0.6;
  box-shadow: none;
  cursor: not-allowed;
}

.btn-secondary,
.btn-add-device {
  padding: 10px 18px;
  background: #fff0f0;
  color: #ff6b6b;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 600;
}

.btn-add-device:hover {
  background: #ffe0e0;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 24px;
  padding: 32px 32px 0 32px;
}

.section-header h2 {
  font-size: 22px;
  font-weight: 800;
  color: #2c3e50;
  margin: 0 0 6px;
}

.devices-grid {
  display: grid;
  gap: 16px;
  padding: 0 32px 32px 32px;
}

.device-card {
  background: #F8FAFC;
  border-radius: 20px;
  padding: 24px;
  border: 1px solid transparent;
  position: relative;
  transition: transform 0.2s, box-shadow 0.2s;
}

.device-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.03);
  border-color: #f1f5f9;
}

.device-status {
  position: absolute;
  top: 16px;
  right: 16px;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.device-status.online {
  background: #DCFCE7;
  color: #16A34A;
}

.device-status.offline {
  background: #E2E8F0;
  color: #64748B;
}

.device-icon {
  font-size: 36px;
  margin-bottom: 12px;
}

.device-card h3 {
  font-size: 18px;
  font-weight: 700;
  color: #2c3e50;
  margin-bottom: 4px;
}

.device-id {
  font-size: 13px;
  color: #94A3B8;
  font-family: monospace;
  margin-bottom: 16px;
}

.device-meta {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #64748B;
  font-weight: 500;
}

.device-heartbeat {
  margin-top: 12px;
  font-size: 13px;
  color: #94A3B8;
}

.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.4);
  backdrop-filter: blur(8px);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-content {
  background: white;
  border-radius: 32px;
  padding: 32px 32px;
  width: 90%;
  max-width: 420px;
  box-shadow: 0 24px 64px rgba(0,0,0,0.12);
  transform: scale(0.95);
  animation: modalPop 0.3s cubic-bezier(0.18, 0.89, 0.32, 1.28) forwards;
}

@keyframes modalPop {
  to { transform: scale(1); }
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.modal-header h3 {
  font-size: 20px;
  font-weight: 800;
  color: #2c3e50;
  margin: 0;
}

.close-btn {
  background: #F1F5F9;
  border: none;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  color: #64748B;
  cursor: pointer;
  transition: all 0.2s;
}

.close-btn:hover {
  background: #E2E8F0;
  color: #0F172A;
}

@media (max-width: 640px) {
  .bind-card,
  .modal-content {
    padding: 24px;
  }

  .section-header {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>


