<template>
  <view class="page">
    <desktop-sidebar />
    <tm-navbar title="学生管理" :left-icon="true" />

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 过滤工具栏 -->
      <view class="toolbar">
        <view class="search-box">
          <tm-input v-model="searchText" placeholder="搜索姓名/学号" :showClear="true" />
        </view>
        <picker :range="classNames" @change="onClassFilterChange">
          <tm-button size="s" skin="outlined">{{ selectedClassName }}</tm-button>
        </picker>
        <view class="status-filter">
          <tm-button
            size="xs"
            :skin="statusFilter === '' ? '' : 'outlined'"
            @click="statusFilter = ''"
          >全部</tm-button>
          <tm-button
            size="xs"
            color="green"
            :skin="statusFilter === 'active' ? '' : 'outlined'"
            @click="statusFilter = 'active'"
          >正常</tm-button>
          <tm-button
            size="xs"
            color="red"
            :skin="statusFilter === 'banned' ? '' : 'outlined'"
            @click="statusFilter = 'banned'"
          >已封禁</tm-button>
        </view>
        <tm-button size="s" @click="openAddModal">新增学生</tm-button>
      </view>

      <!-- 计数 -->
      <view class="count-bar">
        <tm-tag color="blue" size="s">共 {{ filteredStudents.length }} 人</tm-tag>
      </view>

      <!-- 学生列表 -->
      <view v-if="filteredStudents.length > 0" class="card-grid">
        <tm-sheet
          v-for="s in filteredStudents"
          :key="s.id"
          :margin="[16, 8]"
          :padding="[24, 24]"
          :round="12"
        >
          <view class="card-header">
            <view class="name-row">
              <tm-text :font-size="30" :font-weight="600" :label="s.name" />
              <tm-tag
                :color="s.status === 'banned' ? 'red' : 'green'"
                size="xs"
                style="margin-left: 12rpx;"
              >{{ s.status === 'banned' ? '已封禁' : '正常' }}</tm-tag>
            </view>
          </view>
          <tm-text :font-size="24" color="grey" :label="'学号: ' + s.student_id" class="meta-line" />
          <tm-text :font-size="24" color="grey" :label="'班级: ' + (s.class_name || '未分配')" class="meta-line" />
          <tm-text v-if="s.parent_name" :font-size="24" color="grey" :label="'家长: ' + s.parent_name" class="meta-line" />
          <tm-text v-if="s.parent_phone" :font-size="24" color="grey" :label="'家长电话: ' + s.parent_phone" class="meta-line" />
          <tm-text v-if="s.last_active" :font-size="22" color="grey" :label="'最后活跃: ' + formatTime(s.last_active)" class="meta-line" />
          <view class="action-row">
            <tm-button size="xs" skin="outlined" @click="openTransferModal(s)">调班</tm-button>
            <tm-button
              size="xs"
              skin="outlined"
              :color="s.status === 'banned' ? 'green' : 'red'"
              @click="handleToggleBan(s)"
            >{{ s.status === 'banned' ? '解封' : '封禁' }}</tm-button>
          </view>
        </tm-sheet>
      </view>

      <!-- 空状态 -->
      <tm-sheet v-else-if="!loading" :margin="[32, 80]" :padding="[48, 48]" :round="12">
        <view class="empty-state">
          <tm-icon name="group-line" :font-size="80" color="grey" />
          <tm-text :font-size="30" color="grey" label="暂无学生" class="empty-title" />
          <tm-text :font-size="24" color="grey" label="点击「新增学生」添加" />
        </view>
      </tm-sheet>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 新增学生弹窗 -->
    <tm-modal
      :show="showAddModal"
      title="新增学生"
      @confirm="handleAddStudent"
      @cancel="showAddModal = false"
      @update:show="showAddModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="26" color="grey" label="姓名 *" class="field-label" />
        <tm-input v-model="addForm.name" placeholder="请输入姓名" />

        <tm-text :font-size="26" color="grey" label="学号 *" class="field-label" />
        <tm-input v-model="addForm.student_id" placeholder="请输入学号" />

        <tm-text :font-size="26" color="grey" label="班级" class="field-label" />
        <picker :range="classNamesForForm" @change="onAddClassChange">
          <view class="picker-display">
            <tm-text :font-size="26" :label="addForm.class_id ? getClassName(addForm.class_id) : '请选择班级'" :color="addForm.class_id ? '' : 'grey'" />
            <tm-icon name="arrow-down-s-line" :font-size="24" color="grey" />
          </view>
        </picker>

        <tm-text :font-size="26" color="grey" label="家长姓名" class="field-label" />
        <tm-input v-model="addForm.parent_name" placeholder="请输入家长姓名" />

        <tm-text :font-size="26" color="grey" label="家长电话" class="field-label" />
        <tm-input v-model="addForm.parent_phone" placeholder="请输入家长电话" />
      </view>
    </tm-modal>

    <!-- 调班弹窗 -->
    <tm-modal
      :show="showTransferModal"
      title="学生调班"
      @confirm="handleTransfer"
      @cancel="showTransferModal = false"
      @update:show="showTransferModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="28" :label="'学生: ' + (transferTarget?.name || '')" />
        <tm-text :font-size="26" color="grey" label="目标班级" class="field-label" />
        <picker :range="classNamesForForm" @change="onTransferClassChange">
          <view class="picker-display">
            <tm-text :font-size="26" :label="transferClassId ? getClassName(transferClassId) : '请选择班级'" :color="transferClassId ? '' : 'grey'" />
            <tm-icon name="arrow-down-s-line" :font-size="24" color="grey" />
          </view>
        </picker>
      </view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/modules/admin'

interface Student {
  id: string
  name: string
  student_id: string
  class_id?: string
  class_name?: string
  parent_name?: string
  parent_phone?: string
  status: string
  last_active?: string
}

interface ClassItem {
  id: string
  name: string
}

const loading = ref(false)
const refreshing = ref(false)
const students = ref<Student[]>([])
const classes = ref<ClassItem[]>([])

// 过滤
const searchText = ref('')
const classFilter = ref('')
const statusFilter = ref('')

// 新增弹窗
const showAddModal = ref(false)
const addForm = ref({ name: '', student_id: '', class_id: '', parent_name: '', parent_phone: '' })

// 调班弹窗
const showTransferModal = ref(false)
const transferTarget = ref<Student | null>(null)
const transferClassId = ref('')

// 班级下拉选项（过滤栏：含"全部班级"）
const classNames = computed(() => ['全部班级', ...classes.value.map(c => c.name)])
const selectedClassName = computed(() => {
  if (!classFilter.value) return '全部班级'
  return classes.value.find(c => c.id === classFilter.value)?.name || '全部班级'
})

// 班级下拉选项（表单：纯班级列表）
const classNamesForForm = computed(() => classes.value.map(c => c.name))

const filteredStudents = computed(() => {
  let list = students.value
  const q = searchText.value.trim().toLowerCase()
  if (q) {
    list = list.filter(s => s.name.toLowerCase().includes(q) || s.student_id.toLowerCase().includes(q))
  }
  if (classFilter.value) {
    list = list.filter(s => s.class_id === classFilter.value)
  }
  if (statusFilter.value) {
    list = list.filter(s => s.status === statusFilter.value)
  }
  return list
})

onMounted(() => {
  fetchStudents()
  fetchClasses()
})

async function fetchStudents() {
  loading.value = true
  try {
    const params: Record<string, string> = {}
    if (searchText.value.trim()) params.search = searchText.value.trim()
    if (classFilter.value) params.class_id = classFilter.value
    if (statusFilter.value) params.status = statusFilter.value
    const res = await adminApi.getStudents(params)
    students.value = res.data || []
  } catch (e: any) {
    uni.showToast({ title: e.message || '加载失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function fetchClasses() {
  try {
    const res = await adminApi.getClasses()
    classes.value = res.data || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
}

async function onRefresh() {
  refreshing.value = true
  await Promise.all([fetchStudents(), fetchClasses()])
  refreshing.value = false
}

function onClassFilterChange(e: any) {
  const idx = e.detail.value as number
  classFilter.value = idx === 0 ? '' : classes.value[idx - 1]?.id || ''
}

function getClassName(classId: string): string {
  return classes.value.find(c => c.id === classId)?.name || '未知班级'
}

// 新增学生
function openAddModal() {
  addForm.value = { name: '', student_id: '', class_id: '', parent_name: '', parent_phone: '' }
  showAddModal.value = true
}

function onAddClassChange(e: any) {
  const idx = e.detail.value as number
  addForm.value.class_id = classes.value[idx]?.id || ''
}

async function handleAddStudent() {
  if (!addForm.value.name.trim()) {
    uni.showToast({ title: '请输入姓名', icon: 'none' })
    return
  }
  if (!addForm.value.student_id.trim()) {
    uni.showToast({ title: '请输入学号', icon: 'none' })
    return
  }
  try {
    await adminApi.createStudent({
      name: addForm.value.name,
      student_id: addForm.value.student_id,
      class_id: addForm.value.class_id || undefined,
      parent_name: addForm.value.parent_name || undefined,
      parent_phone: addForm.value.parent_phone || undefined,
    })
    showAddModal.value = false
    uni.showToast({ title: '创建成功', icon: 'success' })
    await fetchStudents()
  } catch (e: any) {
    uni.showToast({ title: e.message || '创建失败', icon: 'none' })
  }
}

// 调班
function openTransferModal(s: Student) {
  transferTarget.value = s
  transferClassId.value = ''
  showTransferModal.value = true
}

function onTransferClassChange(e: any) {
  const idx = e.detail.value as number
  transferClassId.value = classes.value[idx]?.id || ''
}

async function handleTransfer() {
  if (!transferTarget.value || !transferClassId.value) {
    uni.showToast({ title: '请选择目标班级', icon: 'none' })
    return
  }
  try {
    await adminApi.transferStudent(transferTarget.value.id, transferClassId.value)
    showTransferModal.value = false
    uni.showToast({ title: '调班成功', icon: 'success' })
    await fetchStudents()
  } catch (e: any) {
    uni.showToast({ title: e.message || '调班失败', icon: 'none' })
  }
}

// 封禁/解封
async function handleToggleBan(s: Student) {
  const action = s.status === 'banned' ? '解封' : '封禁'
  uni.showModal({
    title: '确认操作',
    content: `确定要${action}「${s.name}」吗？`,
    success: async (result) => {
      if (!result.confirm) return
      try {
        await adminApi.toggleBanStudent(s.id)
        uni.showToast({ title: `${action}成功`, icon: 'success' })
        await fetchStudents()
      } catch (e: any) {
        uni.showToast({ title: e.message || `${action}失败`, icon: 'none' })
      }
    },
  })
}

function formatTime(ts: string) {
  const d = new Date(ts)
  const pad = (n: number) => n.toString().padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
</script>

<style scoped>
.content { flex: 1; }

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16rpx;
  padding: 16rpx 24rpx;
}
.search-box { flex: 1; min-width: 240rpx; }
.status-filter { display: flex; gap: 8rpx; }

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

.picker-display {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 20rpx;
  border: 1rpx solid #e0e0e0;
  border-radius: 8rpx;
  background: #fafafa;
}

@media screen and (min-width: 768px) {
  .card-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>
