<template>
  <view class="page">
    <tm-navbar title="教师资料" :left-icon="true" />

    <scroll-view scroll-y class="content">
      <!-- 头像区 -->
      <view class="avatar-section">
        <view class="avatar-large" :style="{ background: '#4361ee' }">
          {{ (profile.name || auth.currentUser?.username || '?')[0] }}
        </view>
        <text class="avatar-name">{{ profile.name || auth.currentUser?.username || '教师' }}</text>
        <tm-tag size="s" bgColor="primary">教师</tm-tag>
      </view>

      <!-- 基本信息 -->
      <view class="section-header">
        <view style="display:flex; align-items:center; justify-content:space-between;">
          <tm-text label="基本信息" :fontSize="28" color="#999" />
          <tm-button size="xs" :skin="editing ? 'normal' : 'outlined'" @click="toggleEdit">
            {{ editing ? '完成' : '编辑' }}
          </tm-button>
        </view>
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]" :shadow="2">
        <tm-cell title="教师姓名" :link="false">
          <template #right>
            <tm-input v-if="editing" v-model="profile.name" placeholder="请输入姓名" style="width: 200rpx; text-align: right;" />
            <tm-text v-else :label="profile.name || '-'" :fontSize="28" color="#333" />
          </template>
        </tm-cell>
        <tm-cell title="工号" :desc="profile.employee_id || '-'" :link="false" />
        <tm-cell title="联系电话" :link="false">
          <template #right>
            <tm-input v-if="editing" v-model="profile.phone" placeholder="请输入电话" style="width: 240rpx; text-align: right;" />
            <tm-text v-else :label="profile.phone || '-'" :fontSize="28" color="#333" />
          </template>
        </tm-cell>
        <tm-cell title="所属学校" :desc="profile.school || '未设置'" :link="false" />
        <tm-cell title="负责班级" :desc="profile.classes || '-'" :link="false" :showBottomBorder="false" />
      </tm-sheet>

      <!-- 账户管理 -->
      <view class="section-header">
        <tm-text label="账户管理" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]" :shadow="2">
        <tm-cell title="修改密码" link @click="handleChangePassword" />
        <tm-cell title="退出登录" :showBottomBorder="false" link @click="handleLogout">
          <template #right>
            <tm-text label="退出" :fontSize="28" color="#ef4444" />
          </template>
        </tm-cell>
      </tm-sheet>

      <view style="height: 60rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useAuthStore } from '@/store/auth'
// BE-01: 模块已弃用（v1.35），路径迁至 _deprecated/，待 PG-01~12 重写时移除
import { teacherApi } from '@/api/_deprecated/teacher'

const auth = useAuthStore()
const editing = ref(false)

const profile = reactive({
  name: '',
  employee_id: '',
  phone: '',
  school: '',
  classes: '',
})

function toggleEdit() {
  if (editing.value) {
    // 完成编辑 — 暂时仅本地保存，后续可对接 API
    uni.showToast({ title: '已保存', icon: 'success' })
  }
  editing.value = !editing.value
}

function handleChangePassword() {
  uni.showToast({ title: '请联系管理员', icon: 'none' })
}

function handleLogout() {
  uni.showModal({
    title: '退出登录',
    content: '确认退出当前账户？',
    success: (res) => {
      if (res.confirm) auth.logout()
    },
  })
}

onMounted(async () => {
  // 从 stats 接口获取教师信息
  try {
    const res = await teacherApi.getStats()
    profile.name = res.teacher_name || auth.currentUser?.username || ''
    profile.employee_id = res.employee_id || ''
    profile.phone = res.phone || ''
    profile.school = res.school || ''
    profile.classes = res.class_names?.join('、') || res.class_name || ''
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
    profile.name = auth.currentUser?.username || ''
  }
})
</script>

<style scoped>
.content { height: calc(100vh - 100rpx); }
.section-header { padding: 24rpx 32rpx 12rpx; }

.avatar-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16rpx;
  padding: 48rpx 0 32rpx;
}
.avatar-large {
  width: 160rpx;
  height: 160rpx;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 36px;
  font-weight: 700;
}
.avatar-name {
  font-size: 20px;
  font-weight: 600;
  color: #333;
}

@media screen and (min-width: 768px) {
  .page { max-width: 600px; margin: 0 auto; }
}
</style>
