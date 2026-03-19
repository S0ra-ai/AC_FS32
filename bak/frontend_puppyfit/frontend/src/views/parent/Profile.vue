<template>
  <div class="profile-container">
    <header class="section-header">
      <h2>个人中心</h2>
      <p>管理孩子信息与账号安全</p>
    </header>

    <!-- Premium Segmented Tab Navigation -->
    <div class="segmented-control">
      <div 
        class="segment-bg" 
        :style="`transform: translateX(${['info', 'device', 'account'].indexOf(activeTab) * 100}%)`"
      ></div>
      <button class="segment-btn" :class="{ active: activeTab === 'info' }" @click="activeTab = 'info'">个人资料</button>
      <button class="segment-btn" :class="{ active: activeTab === 'device' }" @click="activeTab = 'device'">设备管理</button>
      <button class="segment-btn" :class="{ active: activeTab === 'account' }" @click="activeTab = 'account'">账号安全</button>
    </div>

    <div class="profile-content">
      <!-- Tab 1: Child Info Premium Card -->
      <transition name="fade-slide" mode="out-in">
        <div class="premium-card info-card" v-if="activeTab === 'info'" key="info">
          <div class="card-topping">
            <button class="icon-edit-btn" @click="isEditing = !isEditing" :title="isEditing ? '取消' : '编辑'">
              <span v-if="!isEditing">✏️ 编辑</span>
              <span v-else>✕ 取消</span>
            </button>
          </div>
          
          <div class="info-body">
            <!-- Avatar Section -->
            <div class="avatar-hero">
              <div class="avatar-wrapper">
                <img :src="userInfo.avatar" alt="Avatar" class="avatar-img" />
                <button v-if="isEditing" class="camera-btn" title="更换头像">
                  📸
                </button>
              </div>
              <h3 class="user-big-name">{{ userInfo.name || '未命名' }}</h3>
              <p class="user-role-badge">PuppyFit 小学员</p>
            </div>

            <!-- Soft Form Grid -->
            <div class="soft-form-grid">
              <div class="soft-group">
                <label>班级 <span class="readonly-hint" v-if="isEditing">（仅管理员可改）</span></label>
                <div class="static-val">{{ userInfo.classNum || '未设置' }}</div>
              </div>

              <div class="soft-group">
                <label>学号</label>
                <div class="static-val">{{ userInfo.studentId || '未分配' }}</div>
              </div>

              <div class="soft-group">
                <label>家长姓名</label>
                <input v-if="isEditing" v-model="editForm.parentName" type="text" placeholder="输入家长姓名" class="soft-input"/>
                <div v-else class="static-val">{{ userInfo.parentName || '未设置' }}</div>
              </div>

              <div class="soft-group">
                <label>手机号</label>
                <input v-if="isEditing" v-model="editForm.phone" type="tel" placeholder="输入手机号" class="soft-input"/>
                <div v-else class="static-val">{{ userInfo.phone || '未设置' }}</div>
              </div>

              <div class="soft-group full-width">
                <label>邮箱</label>
                <input v-if="isEditing" v-model="editForm.email" type="email" placeholder="输入邮箱地址" class="soft-input"/>
                <div v-else class="static-val">{{ userInfo.email || '未设置' }}</div>
              </div>
            </div>
          </div>

          <div class="card-footer" v-if="isEditing">
            <button class="premium-save-btn" @click="saveProfile" :disabled="loading">
              {{ loading ? '保存中...' : '保存更改' }}
            </button>
          </div>
        </div>

        <!-- Tab 2: Device Management -->
        <div class="premium-card device-card" v-else-if="activeTab === 'device'" key="device">
          <DeviceBind @done="handleDeviceBound" />
        </div>

        <!-- Tab 3: Account Security List -->
        <div class="premium-card account-card" v-else-if="activeTab === 'account'" key="account">
          <div class="list-group">
            <button class="list-item" type="button">
              <div class="item-left">
                <span class="item-icon">🔒</span>
                <span>修改登录密码</span>
              </div>
              <span class="item-arrow">›</span>
            </button>
            <button class="list-item danger-item" type="button" @click="showLogoutModal = true">
              <div class="item-left">
                <span class="item-icon">🚪</span>
                <span>退出登录</span>
              </div>
              <span class="item-arrow">›</span>
            </button>
          </div>
        </div>
      </transition>
    </div>

    <!-- 退出确认模态框 -->
    <div v-if="showLogoutModal" class="logout-modal-overlay" @click.self="showLogoutModal = false">
      <div class="premium-modal">
        <div class="modal-icon">👋</div>
        <h3>准备离开？</h3>
        <p>确定要退出当前账号的登录吗</p>
        <div class="modal-actions">
          <button class="p-btn cancel" @click="showLogoutModal = false">再看看</button>
          <button class="p-btn confirm" @click="confirmLogout">确认退出</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { apiGet, apiPost } from '../../api/realApi'
import { useRouter } from 'vue-router'
import DeviceBind from './DeviceBind.vue'

const emit = defineEmits(['device-bound'])
const router = useRouter()
const userInfo = ref({})
const isEditing = ref(false)
const loading = ref(false)
const showLogoutModal = ref(false)
const hasBoundDevice = ref(false)
const activeTab = ref('info') // 'info' | 'device' | 'account'

const editForm = reactive({
  name: '',
  parentName: '',
  phone: '',
  email: ''
})

onMounted(async () => {
  // 先从 localStorage 快速显示
  const storedUser = JSON.parse(localStorage.getItem('user') || '{}')
  userInfo.value = {
    avatar: 'https://api.dicebear.com/7.x/avataaars/svg?seed=Felix',
    ...storedUser
  }
  Object.assign(editForm, userInfo.value)

  // 再从后端获取最新资料
  try {
    const res = await apiGet('/api/parent/profile')
    if (res.code === 200 && res.data) {
      userInfo.value = { ...userInfo.value, ...res.data }
      Object.assign(editForm, userInfo.value)
    }
  } catch (e) {
    console.warn('获取最新资料失败，使用本地缓存', e)
  }
})

const saveProfile = async () => {
  loading.value = true
  try {
    const uid = userInfo.value.user_id || userInfo.value.studentId || userInfo.value.username || ''
    const payload = {
      user_id: uid,
      name: editForm.name,
      parentName: editForm.parentName,
      phone: editForm.phone || undefined,
      email: editForm.email || undefined
    }
    const res = await apiPost('/api/parent/update', payload)
    if (res.code === 200) {
      userInfo.value = { ...userInfo.value, name: editForm.name, parentName: editForm.parentName, phone: editForm.phone, email: editForm.email }
      isEditing.value = false
      alert('保存成功！')
    } else {
      alert(res.message || '保存失败')
    }
  } catch (err) {
    console.error(err)
    alert('保存失败：' + (err.message || '网络错误'))
  } finally {
    loading.value = false
  }
}

const handleDeviceBound = () => {
  hasBoundDevice.value = true
  emit('device-bound')
}

const confirmLogout = () => {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  router.push('/login')
}
</script>

<style scoped>
/* Premium Global Container */
.profile-container {
  display: flex;
  flex-direction: column;
  gap: 32px;
  padding: 40px 20px;
  max-width: 700px;
  margin: 0 auto;
  font-family: "Inter", -apple-system, sans-serif;
}

/* Header */
.section-header {
  text-align: center;
}
.section-header h2 {
  color: #2c3e50; /* Matches Dashboard title */
  font-size: 28px;
  font-weight: 800;
  margin: 0 0 8px;
  letter-spacing: -0.02em;
}
.section-header p {
  color: #7f8c8d; /* Matches Dashboard subtitle */
  font-size: 15px;
  margin: 0;
}

/* iOS Style Segmented Control */
.segmented-control {
  display: flex;
  position: relative;
  background: rgba(241, 245, 249, 0.8);
  backdrop-filter: blur(12px);
  padding: 6px;
  border-radius: 999px;
  box-shadow: inset 0 2px 4px rgba(0,0,0,0.02);
  margin: 0 auto;
  width: 100%;
  max-width: 480px;
}
.segment-bg {
  position: absolute;
  top: 6px;
  bottom: 6px;
  left: 6px;
  width: calc((100% - 12px) / 3);
  background: white;
  border-radius: 999px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
  transition: transform 0.4s cubic-bezier(0.18, 0.89, 0.32, 1.28);
  pointer-events: none;
}
.segment-btn {
  flex: 1;
  background: transparent;
  border: none;
  padding: 12px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #7f8c8d; /* Muted text */
  cursor: pointer;
  position: relative;
  z-index: 1;
  transition: color 0.3s;
}
.segment-btn.active {
  color: #ff6b6b; /* PuppyFit Brand Red */
}

/* Content Area Animations */
.profile-content {
  position: relative;
}
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}
.fade-slide-enter-from {
  opacity: 0;
  transform: translateY(15px);
}
.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(-15px);
}

/* Premium Cards aligned to Dashboard */
.premium-card {
  background: white;
  border-radius: 24px; /* Matched Dashboard */
  box-shadow: 0 4px 20px rgba(0,0,0,0.03); /* Softer shadow like Dashboard */
  padding: 32px;
  border: 1px solid #eaedf0; /* Matched Dashboard border */
  overflow: hidden;
}

/* Info Card Specifics */
.card-topping {
  display: flex;
  justify-content: flex-end;
  margin-bottom: -10px;
}
.icon-edit-btn {
  background: #F1F5F9;
  border: none;
  padding: 8px 16px;
  border-radius: 999px;
  color: #475569;
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}
.icon-edit-btn:hover {
  background: #E2E8F0;
  color: #2c3e50;
}

.info-body {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 40px;
}

/* Avatar Hero */
.avatar-hero {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}
.avatar-wrapper {
  position: relative;
  margin-bottom: 16px;
}
.avatar-img {
  width: 110px;
  height: 110px;
  border-radius: 50%;
  object-fit: cover;
  box-shadow: 0 8px 24px rgba(255, 107, 107, 0.2); /* Brand red shadow */
  border: 4px solid white;
}
.camera-btn {
  position: absolute;
  bottom: 0;
  right: 0;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: white;
  border: none;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-size: 16px;
  transition: transform 0.2s;
}
.camera-btn:hover {
  transform: scale(1.1);
}
.user-big-name {
  font-size: 24px;
  font-weight: 800;
  color: #2c3e50;
  margin: 0 0 6px;
}
.user-role-badge {
  background: #fff0f0; /* Weak red background */
  color: #ff6b6b; /* Brand red text */
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  margin: 0;
}

/* Soft Form Fields */
.soft-form-grid {
  width: 100%;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}
.full-width {
  grid-column: 1 / -1;
}

.soft-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.soft-group label {
  font-size: 13px;
  font-weight: 600;
  color: #7f8c8d;
  padding-left: 4px;
}
.readonly-hint {
  font-weight: 400;
  color: #CBD5E1;
}

.static-val {
  font-size: 15px;
  color: #2c3e50;
  font-weight: 600;
  padding: 12px 16px;
  background: #F8FAFC;
  border-radius: 14px;
}
.soft-input {
  width: 100%;
  padding: 12px 16px;
  background: #F1F5F9;
  border: 1px solid transparent;
  border-radius: 14px;
  font-size: 15px;
  color: #2c3e50;
  font-weight: 500;
  outline: none;
  transition: all 0.3s;
  box-sizing: border-box;
}
.soft-input:focus {
  background: white;
  border-color: #ff6b6b; /* Brand red focus */
  box-shadow: 0 4px 20px rgba(255, 107, 107, 0.1);
}

.card-footer {
  margin-top: 40px;
  display: flex;
  justify-content: stretch;
}
.premium-save-btn {
  flex: 1;
  background: #ff6b6b; /* Brand Red */
  color: white;
  border: none;
  padding: 16px;
  border-radius: 16px;
  font-size: 16px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 8px 24px rgba(255, 107, 107, 0.3);
  transition: all 0.2s cubic-bezier(0.18, 0.89, 0.32, 1.28);
}
.premium-save-btn:active:not(:disabled) {
  transform: scale(0.97);
  box-shadow: 0 4px 12px rgba(255, 107, 107, 0.2);
}
.premium-save-btn:disabled {
  opacity: 0.6;
  box-shadow: none;
}

/* Device Tab */
.premium-card.device-card {
  padding: 0; /* Let inner component handle padding if needed, or 0 is cleaner for lists */
}

/* Account Security List Group */
.list-group {
  display: flex;
  flex-direction: column;
}
.list-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 8px;
  background: transparent;
  border: none;
  border-bottom: 1px solid #F1F5F9;
  cursor: pointer;
  transition: background 0.2s;
  border-radius: 12px;
}
.list-item:last-child {
  border-bottom: none;
}
.list-item:active {
  background: #F8FAFC;
}
.item-left {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 16px;
  font-weight: 600;
  color: #2c3e50;
}
.item-icon {
  font-size: 20px;
  background: #F1F5F9;
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 10px;
}
.item-arrow {
  color: #CBD5E1;
  font-size: 24px;
  font-weight: 300;
}
.danger-item .item-left span:last-child {
  color: #EF4444;
}
.danger-item .item-icon {
  background: #FEF2F2;
}

/* Premium Modal */
.logout-modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(15, 23, 42, 0.4);
  backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}
.premium-modal {
  background: white;
  border-radius: 32px;
  padding: 40px;
  text-align: center;
  width: 380px;
  max-width: 90%;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.12);
  transform: scale(0.95);
  animation: modalPop 0.3s cubic-bezier(0.18, 0.89, 0.32, 1.28) forwards;
}
@keyframes modalPop {
  to { transform: scale(1); }
}
.modal-icon {
  font-size: 48px;
  margin-bottom: 16px;
}
.premium-modal h3 {
  margin: 0 0 8px 0;
  color: #2c3e50;
  font-size: 22px;
  font-weight: 800;
}
.premium-modal p {
  color: #7f8c8d;
  margin: 0 0 32px 0;
  font-size: 15px;
}
.modal-actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.p-btn {
  width: 100%;
  padding: 16px;
  border-radius: 16px;
  font-size: 15px;
  font-weight: 700;
  cursor: pointer;
  border: none;
  transition: all 0.2s;
}
.p-btn.confirm {
  background: #FEF2F2;
  color: #EF4444;
}
.p-btn.confirm:hover { background: #FEE2E2; }
.p-btn.cancel {
  background: #F1F5F9;
  color: #475569;
}
.p-btn.cancel:hover { background: #E2E8F0; }

@media (max-width: 640px) {
  .soft-form-grid {
    grid-template-columns: 1fr;
  }
  .premium-card {
    padding: 24px;
    border-radius: 20px;
  }
}
</style>

