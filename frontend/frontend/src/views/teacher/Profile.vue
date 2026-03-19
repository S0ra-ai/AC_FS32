<template>
  <div class="profile-container">
    <header class="section-header">
      <h2>个人中心 <svg style="vertical-align:-4px;margin-left:4px" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg></h2>
      <p>管理个人资料与班级信息</p>
    </header>

    <div class="profile-content">
      <div class="info-card">
        <div class="card-header">
          <h3>教师信息</h3>
          <button class="edit-btn" @click="toggleEdit">
            {{ isEditing ? '取消编辑' : '编辑资料' }}
          </button>
        </div>

        <div v-if="saveError" class="feedback-banner">{{ saveError }}</div>

        <div class="feedback-banner info-banner">
          当前页面未接入教师资料读取接口，已移除本地缓存展示。若需显示实时资料，请后端补充读取接口。
        </div>

        <div class="info-body">
          <div class="avatar-section">
            <div class="avatar-placeholder">{{ userInfo.name?.[0] || '教' }}</div>
            <div class="avatar-tip">当前页仅展示本次会话内成功保存的数据，不再从本地缓存回填资料。</div>
          </div>

          <div class="form-grid">
            <div class="form-group">
              <label>教师姓名</label>
              <input v-if="isEditing" v-model="editForm.name" type="text" placeholder="请输入姓名" />
              <div v-else class="static-val">{{ userInfo.name || '未设置' }}</div>
            </div>

            <div class="form-group">
              <label>所属学校</label>
              <div class="static-val">{{ userInfo.school || '未设置' }}<span v-if="isEditing" class="readonly-hint">（由管理员设置）</span></div>
            </div>

            <div class="form-group">
              <label>任教科目</label>
              <div class="static-val">{{ userInfo.subject || '未设置' }}<span v-if="isEditing" class="readonly-hint">（由管理员设置）</span></div>
            </div>

            <div class="form-group">
              <label>负责班级</label>
              <div class="static-val">{{ userInfo.classNum || '未设置' }}<span v-if="isEditing" class="readonly-hint">（由管理员设置）</span></div>
            </div>

            <div class="form-group">
              <label>工号</label>
              <div class="static-val">{{ userInfo.employeeId || userInfo.teacherId || '未设置' }}</div>
            </div>

            <div class="form-group">
              <label>联系电话</label>
              <input v-if="isEditing" v-model="editForm.phone" type="text" placeholder="请输入手机号" />
              <div v-else class="static-val">{{ userInfo.phone || '未设置' }}</div>
            </div>
          </div>
        </div>

        <div class="card-footer" v-if="isEditing">
          <button class="save-btn" @click="saveProfile" :disabled="loading">
            {{ loading ? '保存中...' : '保存修改' }}
          </button>
        </div>
      </div>

      <div class="info-card account-card">
        <div class="card-header">
          <h3>账号管理</h3>
        </div>
        <div class="account-actions">
          <button class="action-btn outline" type="button">修改登录密码</button>
          <button class="action-btn danger" type="button" @click="showLogoutModal = true">退出登录</button>
        </div>
      </div>
    </div>

    <div v-if="showLogoutModal" class="logout-modal-overlay" @click.self="showLogoutModal = false">
      <div class="logout-modal">
        <h3>确认退出</h3>
        <p>你确定要退出登录吗？</p>
        <div class="logout-modal-actions">
          <button class="modal-btn cancel" @click="showLogoutModal = false">取消</button>
          <button class="modal-btn confirm" @click="confirmLogout">确认退出</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { updateTeacherProfile } from '../../api/v4Api'

const router = useRouter()
const userInfo = ref({})
const isEditing = ref(false)
const loading = ref(false)
const showLogoutModal = ref(false)
const saveError = ref('')

const editForm = reactive({
  name: '',
  phone: ''
})

const syncForm = () => {
  editForm.name = userInfo.value.name || ''
  editForm.phone = userInfo.value.phone || ''
}

const toggleEdit = () => {
  saveError.value = ''
  isEditing.value = !isEditing.value
  if (isEditing.value) {
    syncForm()
  }
}

const saveProfile = async () => {
  loading.value = true
  saveError.value = ''

  try {
    const payload = {}
    if (editForm.name.trim()) payload.name = editForm.name.trim()
    if (editForm.phone.trim()) payload.phone = editForm.phone.trim()

    const res = await updateTeacherProfile(payload)
    if (res.code === 200) {
      userInfo.value = {
        ...userInfo.value,
        ...payload
      }
      isEditing.value = false
      alert('保存成功！')
    } else {
      saveError.value = res.message || '保存失败'
    }
  } catch (err) {
    saveError.value = err.message || '保存失败'
  } finally {
    loading.value = false
  }
}

const confirmLogout = () => {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  router.push('/login')
}
</script>

<style scoped>
.profile-container {
  padding: 20px;
  max-width: 800px;
  margin: 0 auto;
}

.section-header {
  margin-bottom: 30px;
  text-align: center;
}

.section-header h2 {
  color: #2c3e50;
  margin-bottom: 8px;
}

.section-header p {
  color: #7f8c8d;
}

.info-card {
  background: white;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0,0,0,0.05);
  padding: 24px;
  margin-bottom: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 12px;
  border-bottom: 1px solid #eee;
}

.card-header h3 {
  margin: 0;
  color: #34495e;
  font-size: 18px;
}

.edit-btn {
  color: #3498db;
  background: none;
  border: none;
  cursor: pointer;
  font-weight: 500;
}

.feedback-banner {
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 10px;
  background: #FFFBEB;
  color: #B45309;
  border: 1px solid #FCD34D;
}

.info-banner {
  background: #EFF6FF;
  color: #1D4ED8;
  border-color: #93C5FD;
}

.info-body {
  display: flex;
  gap: 32px;
}

.avatar-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 120px;
  gap: 10px;
}

.avatar-placeholder {
  width: 100px;
  height: 100px;
  background: #faad14;
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 36px;
  font-weight: bold;
  border: 4px solid #fff7e6;
}

.avatar-tip {
  font-size: 12px;
  color: #64748B;
  text-align: center;
  line-height: 1.6;
}

.form-grid {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.form-group {
  display: flex;
  flex-direction: column;
}

.form-group label {
  font-weight: 500;
  color: #555;
  margin-bottom: 8px;
}

.form-group input {
  padding: 10px 12px;
  border: 1px solid #d9d9d9;
  border-radius: 8px;
  font-size: 14px;
}

.static-val {
  min-height: 40px;
  padding: 10px 0;
  color: #2c3e50;
  border-bottom: 1px dashed #ecf0f1;
}

.readonly-hint {
  margin-left: 6px;
  color: #94A3B8;
  font-size: 12px;
}

.card-footer {
  margin-top: 24px;
  text-align: right;
}

.save-btn {
  background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%);
  color: white;
  border: none;
  padding: 10px 24px;
  border-radius: 8px;
  cursor: pointer;
}

.account-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.action-btn {
  padding: 10px 18px;
  border-radius: 8px;
  border: 1px solid #d9d9d9;
  background: white;
  cursor: pointer;
}

.action-btn.danger {
  color: #DC2626;
  border-color: #FECACA;
  background: #FEF2F2;
}

.logout-modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.35);
  display: flex;
  align-items: center;
  justify-content: center;
}

.logout-modal {
  background: white;
  padding: 24px;
  border-radius: 12px;
  width: 90%;
  max-width: 360px;
}

.logout-modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}

.modal-btn {
  padding: 8px 16px;
  border-radius: 8px;
  border: none;
  cursor: pointer;
}

.modal-btn.cancel {
  background: #E5E7EB;
}

.modal-btn.confirm {
  background: #DC2626;
  color: white;
}

@media (max-width: 768px) {
  .info-body {
    flex-direction: column;
    align-items: center;
  }

  .form-grid {
    grid-template-columns: 1fr;
    width: 100%;
  }
}
</style>
