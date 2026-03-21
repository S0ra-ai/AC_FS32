<template>
  <view class="page">
    <desktop-sidebar />
    <tm-navbar title="教师管理" :left-icon="true" />

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 顶部搜索 + 新增 -->
      <view class="toolbar">
        <view class="search-box">
          <tm-input v-model="searchText" placeholder="搜索姓名/工号" :showClear="true" />
        </view>
        <tm-button size="s" @click="openAddModal">新增教师</tm-button>
      </view>

      <!-- 计数 -->
      <view class="count-bar">
        <tm-tag color="blue" size="s">共 {{ filteredTeachers.length }} 人</tm-tag>
      </view>

      <!-- 教师列表 -->
      <view v-if="filteredTeachers.length > 0" class="card-grid">
        <tm-sheet
          v-for="t in filteredTeachers"
          :key="t.id"
          :margin="[16, 8]"
          :padding="[24, 24]"
          :round="12"
        >
          <view class="card-header">
            <view class="name-row">
              <tm-text :font-size="30" :font-weight="600" :label="t.name" />
              <tm-tag
                :color="t.status === 'active' ? 'green' : 'red'"
                size="xs"
                style="margin-left: 12rpx;"
              >{{ t.status === 'active' ? '正常' : '停用' }}</tm-tag>
            </view>
          </view>
          <tm-text :font-size="24" color="grey" :label="'工号: ' + t.employee_id" class="meta-line" />
          <tm-text v-if="t.phone" :font-size="24" color="grey" :label="'电话: ' + t.phone" class="meta-line" />
          <view class="action-row">
            <tm-button size="xs" skin="outlined" @click="openEditModal(t)">编辑</tm-button>
            <tm-button size="xs" skin="outlined" color="orange" @click="openResetModal(t)">重置密码</tm-button>
          </view>
        </tm-sheet>
      </view>

      <!-- 空状态 -->
      <tm-sheet v-else-if="!loading" :margin="[32, 80]" :padding="[48, 48]" :round="12">
        <view class="empty-state">
          <tm-icon name="user-line" :font-size="80" color="grey" />
          <tm-text :font-size="30" color="grey" label="暂无教师" class="empty-title" />
          <tm-text :font-size="24" color="grey" label="点击「新增教师」添加" />
        </view>
      </tm-sheet>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 新增/编辑弹窗 -->
    <tm-modal
      :show="showFormModal"
      :title="editingTeacher ? '编辑教师' : '新增教师'"
      @confirm="handleSave"
      @cancel="showFormModal = false"
      @update:show="showFormModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="26" color="grey" label="姓名 *" class="field-label" />
        <tm-input v-model="form.name" placeholder="请输入姓名" />

        <tm-text :font-size="26" color="grey" label="工号 *" class="field-label" />
        <tm-input v-model="form.employee_id" placeholder="请输入工号" :disabled="!!editingTeacher" />

        <tm-text :font-size="26" color="grey" label="联系电话" class="field-label" />
        <tm-input v-model="form.phone" placeholder="请输入电话" />

        <tm-text :font-size="26" color="grey" label="状态" class="field-label" />
        <view class="status-row">
          <tm-button
            size="s"
            :skin="form.status === 'active' ? '' : 'outlined'"
            color="green"
            @click="form.status = 'active'"
          >正常</tm-button>
          <tm-button
            size="s"
            :skin="form.status === 'inactive' ? '' : 'outlined'"
            color="red"
            @click="form.status = 'inactive'"
          >停用</tm-button>
        </view>
      </view>
    </tm-modal>

    <!-- 重置密码确认弹窗 -->
    <tm-modal
      :show="showResetModal"
      title="重置密码"
      @confirm="handleResetPassword"
      @cancel="showResetModal = false"
      @update:show="showResetModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="28" color="orange" :label="'确定要重置「' + (resetTarget?.name || '') + '」的密码吗？'" />
        <tm-text :font-size="24" color="grey" label="重置后将生成新的随机密码，请及时通知教师。" class="meta-line" />
      </view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/modules/admin'

interface Teacher {
  id: string
  name: string
  employee_id: string
  phone?: string
  status: string
}

const loading = ref(false)
const refreshing = ref(false)
const teachers = ref<Teacher[]>([])
const searchText = ref('')

// 表单弹窗
const showFormModal = ref(false)
const editingTeacher = ref<Teacher | null>(null)
const form = ref({ name: '', employee_id: '', phone: '', status: 'active' })

// 重置密码弹窗
const showResetModal = ref(false)
const resetTarget = ref<Teacher | null>(null)

const filteredTeachers = computed(() => {
  const q = searchText.value.trim().toLowerCase()
  if (!q) return teachers.value
  return teachers.value.filter(
    t => t.name.toLowerCase().includes(q) || t.employee_id.toLowerCase().includes(q)
  )
})

onMounted(() => {
  fetchTeachers()
})

async function fetchTeachers() {
  loading.value = true
  try {
    const res = await adminApi.getTeachers()
    teachers.value = res.data || []
  } catch (e: any) {
    uni.showToast({ title: e.message || '加载失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function onRefresh() {
  refreshing.value = true
  await fetchTeachers()
  refreshing.value = false
}

function openAddModal() {
  editingTeacher.value = null
  form.value = { name: '', employee_id: '', phone: '', status: 'active' }
  showFormModal.value = true
}

function openEditModal(t: Teacher) {
  editingTeacher.value = t
  form.value = { name: t.name, employee_id: t.employee_id, phone: t.phone || '', status: t.status }
  showFormModal.value = true
}

async function handleSave() {
  if (!form.value.name.trim()) {
    uni.showToast({ title: '请输入姓名', icon: 'none' })
    return
  }
  if (!form.value.employee_id.trim()) {
    uni.showToast({ title: '请输入工号', icon: 'none' })
    return
  }
  try {
    if (editingTeacher.value) {
      await adminApi.updateTeacher(editingTeacher.value.id, {
        name: form.value.name,
        phone: form.value.phone || undefined,
        status: form.value.status,
      })
      uni.showToast({ title: '更新成功', icon: 'success' })
    } else {
      await adminApi.createTeacher({
        name: form.value.name,
        employee_id: form.value.employee_id,
        phone: form.value.phone || undefined,
      })
      uni.showToast({ title: '创建成功', icon: 'success' })
    }
    showFormModal.value = false
    await fetchTeachers()
  } catch (e: any) {
    uni.showToast({ title: e.message || '保存失败', icon: 'none' })
  }
}

function openResetModal(t: Teacher) {
  resetTarget.value = t
  showResetModal.value = true
}

async function handleResetPassword() {
  if (!resetTarget.value) return
  try {
    const res = await adminApi.resetTeacherPassword(resetTarget.value.id)
    showResetModal.value = false
    const newPwd = res.data?.password || res.data?.new_password || '(见返回)'
    uni.showToast({ title: '新密码: ' + newPwd, icon: 'none', duration: 5000 })
  } catch (e: any) {
    uni.showToast({ title: e.message || '重置失败', icon: 'none' })
  }
}
</script>

<style scoped>
.content { flex: 1; }

.toolbar {
  display: flex;
  align-items: center;
  gap: 16rpx;
  padding: 16rpx 24rpx;
}
.search-box { flex: 1; }

.count-bar {
  padding: 0 24rpx 8rpx;
}

.card-header { margin-bottom: 8rpx; }
.name-row { display: flex; align-items: center; }
.meta-line { margin-top: 8rpx; }

.action-row {
  display: flex;
  gap: 16rpx;
  margin-top: 16rpx;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 40rpx 0;
}
.empty-title { margin: 16rpx 0 8rpx; }

.modal-body { padding: 16rpx 0; }
.field-label { margin: 16rpx 0 8rpx; }
.field-label:first-child { margin-top: 0; }
.status-row { display: flex; gap: 16rpx; margin-top: 8rpx; }

@media screen and (min-width: 768px) {
  .card-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
