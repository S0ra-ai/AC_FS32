<template>
  <view class="page">
    <tm-navbar title="班级管理" :left-icon="true" />

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <view class="top-action">
        <tm-button size="n" @click="openCreate">新建班级</tm-button>
      </view>

      <!-- 班级卡片网格 -->
      <view class="class-grid" v-if="classes.length > 0">
        <tm-sheet
          v-for="cls in classes"
          :key="cls.id"
          :margin="[12, 12]"
          :padding="[24, 24]"
          :round="12"
        >
          <view class="card-header">
            <tm-text :font-size="30" :font-weight="600" :label="cls.name" />
            <tm-tag color="blue" size="xs">{{ getGradeName(cls.grade) }}</tm-tag>
          </view>
          <view class="card-meta">
            <view class="meta-line">
              <BaseIcon name="teacher" :size="14" aria-hidden />
              <tm-text :font-size="24" color="grey" :label="cls.head_teacher_name || '暂未分配'" />
            </view>
            <view class="meta-line">
              <BaseIcon name="users" :size="14" aria-hidden />
              <tm-text :font-size="24" color="grey" :label="'学生: ' + (cls.student_count ?? 0)" />
            </view>
          </view>
          <view class="card-actions">
            <tm-button size="xs" skin="outlined" @click="openEdit(cls)">编辑</tm-button>
            <tm-button size="xs" skin="outlined" @click="openBind(cls)">绑定班主任</tm-button>
            <tm-button size="xs" @click="openDetail(cls)">查看详情</tm-button>
          </view>
        </tm-sheet>
      </view>

      <!-- 空状态 -->
      <tm-sheet v-else-if="!loading" :margin="[32, 80]" :padding="[48, 48]" :round="12">
        <view class="empty-state">
          <BaseIcon class="empty-emoji" name="school" :size="40" aria-hidden />
          <tm-text :font-size="30" color="grey" label="暂无班级" class="empty-title" />
          <tm-text :font-size="24" color="grey" label="点击上方按钮新建班级" />
        </view>
      </tm-sheet>

      <view style="height: 40rpx;" />
    </scroll-view>

    <!-- 创建/编辑弹窗 -->
    <tm-modal
      :show="showFormModal"
      :title="editingId ? '编辑班级' : '新建班级'"
      @confirm="handleSave"
      @cancel="showFormModal = false"
      @update:show="showFormModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="26" color="grey" label="班级名称" class="field-label" />
        <tm-input v-model="form.name" placeholder="如: 一(1)班" />

        <tm-text :font-size="26" color="grey" label="年级" class="field-label" />
        <view class="grade-row">
          <tm-button
            v-for="g in 6"
            :key="g"
            size="xs"
            :skin="form.grade === g ? 'normal' : 'outlined'"
            @click="form.grade = g"
          >{{ getGradeName(g) }}</tm-button>
        </view>

        <template v-if="!editingId">
          <tm-text :font-size="26" color="grey" label="班主任（可选）" class="field-label" />
          <picker mode="selector" :range="teacherPickerNames" :value="formTeacherIdx" @change="onFormTeacherChange">
            <view class="picker-trigger">
              <tm-text :font-size="28" :label="formTeacherLabel" :color="form.head_teacher_id ? '' : 'grey'" />
              <tm-icon name="arrow-down-s-line" :font-size="28" color="grey" />
            </view>
          </picker>
        </template>
      </view>
    </tm-modal>

    <!-- 绑定班主任弹窗 -->
    <tm-modal
      :show="showBindModal"
      title="绑定班主任"
      @confirm="handleBind"
      @cancel="showBindModal = false"
      @update:show="showBindModal = $event"
    >
      <view class="modal-body">
        <tm-text :font-size="28" :font-weight="600" :label="'班级: ' + (bindTarget?.name || '')" />
        <tm-text :font-size="26" color="grey" label="选择班主任" class="field-label" />
        <picker mode="selector" :range="teacherNames" :value="bindTeacherIdx" @change="onBindTeacherChange">
          <view class="picker-trigger">
            <tm-text :font-size="28" :label="bindTeacherLabel" :color="bindTeacherId ? '' : 'grey'" />
            <tm-icon name="arrow-down-s-line" :font-size="28" color="grey" />
          </view>
        </picker>
      </view>
    </tm-modal>

    <!-- 班级详情弹窗 -->
    <tm-modal
      :show="showDetailModal"
      :title="detailClass?.name || '班级详情'"
      width="92%"
      height="600"
      :showCancel="false"
      confirmText="关闭"
      @confirm="showDetailModal = false"
      @update:show="showDetailModal = $event"
    >
      <view class="modal-body" v-if="detailClass">
        <view class="detail-info">
          <view class="detail-row">
            <tm-text :font-size="26" color="grey" label="年级：" />
            <tm-tag color="blue" size="xs">{{ getGradeName(detailClass.grade) }}</tm-tag>
          </view>
          <view class="detail-row">
            <tm-text :font-size="26" color="grey" label="班主任：" />
            <tm-text :font-size="26" :label="detailClass.head_teacher_name || '暂未分配'" />
          </view>
        </view>

        <tm-text :font-size="26" :font-weight="600" label="学生列表" class="field-label" />
        <view class="student-table">
          <view class="table-header">
            <view class="col col-sid">学号</view>
            <view class="col col-name">姓名</view>
            <view class="col col-parent">家长</view>
            <view class="col col-status">状态</view>
          </view>
          <view v-for="s in detailStudents" :key="s.id" class="table-row">
            <view class="col col-sid">{{ s.student_id }}</view>
            <view class="col col-name">{{ s.name }}</view>
            <view class="col col-parent">{{ s.parent_name || '-' }}</view>
            <view class="col col-status">
              <tm-tag :color="s.status === 'active' ? 'green' : 'red'" size="xs">
                {{ s.status === 'active' ? '正常' : '禁用' }}
              </tm-tag>
            </view>
          </view>
          <view v-if="detailStudents.length === 0" class="table-empty">
            <tm-text :font-size="24" color="grey" label="暂无学生" />
          </view>
        </view>
      </view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/modules/admin'
import BaseIcon from '@/components/_base/Icon.vue'

const gradeNames = ['', '一年级', '二年级', '三年级', '四年级', '五年级', '六年级']
function getGradeName(g: number) { return gradeNames[g] || `${g}年级` }

const loading = ref(false)
const refreshing = ref(false)
const classes = ref<any[]>([])
const teachers = ref<any[]>([])

// 创建/编辑
const showFormModal = ref(false)
const editingId = ref('')
const form = ref({ name: '', grade: 1, head_teacher_id: '' })
const formTeacherIdx = ref(0)

// 绑定班主任
const showBindModal = ref(false)
const bindTarget = ref<any>(null)
const bindTeacherId = ref('')
const bindTeacherIdx = ref(0)

// 班级详情
const showDetailModal = ref(false)
const detailClass = ref<any>(null)
const detailStudents = ref<any[]>([])

const teacherNames = computed(() => teachers.value.map((t: any) => t.name))
const teacherPickerNames = computed(() => ['不指定', ...teacherNames.value])
const formTeacherLabel = computed(() => {
  if (!form.value.head_teacher_id) return '选择班主任'
  const t = teachers.value.find((t: any) => t.id === form.value.head_teacher_id)
  return t?.name || '选择班主任'
})
const bindTeacherLabel = computed(() => {
  if (!bindTeacherId.value) return '选择班主任'
  const t = teachers.value.find((t: any) => t.id === bindTeacherId.value)
  return t?.name || '选择班主任'
})

onMounted(() => {
  fetchClasses()
  fetchTeachers()
})

async function fetchClasses() {
  loading.value = true
  try {
    const res: any = await adminApi.getClasses()
    classes.value = res.classes || res.data || res || []
  } catch {
    uni.showToast({ title: '加载班级失败', icon: 'none' })
  } finally {
    loading.value = false
  }
}

async function fetchTeachers() {
  try {
    const res: any = await adminApi.getTeachers()
    teachers.value = res.teachers || res.data || res || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
}

async function onRefresh() {
  refreshing.value = true
  await fetchClasses()
  refreshing.value = false
}

function openCreate() {
  editingId.value = ''
  form.value = { name: '', grade: 1, head_teacher_id: '' }
  formTeacherIdx.value = 0
  showFormModal.value = true
}

function openEdit(cls: any) {
  editingId.value = cls.id
  form.value = { name: cls.name, grade: cls.grade, head_teacher_id: '' }
  showFormModal.value = true
}

function openBind(cls: any) {
  bindTarget.value = cls
  bindTeacherId.value = ''
  bindTeacherIdx.value = 0
  showBindModal.value = true
}

async function openDetail(cls: any) {
  detailClass.value = cls
  detailStudents.value = []
  showDetailModal.value = true
  try {
    const res: any = await adminApi.getClassStudents(cls.id)
    detailStudents.value = res.students || res.data || res || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
}

function onFormTeacherChange(e: any) {
  const idx = e.detail.value
  formTeacherIdx.value = idx
  form.value.head_teacher_id = idx === 0 ? '' : (teachers.value[idx - 1]?.id || '')
}

function onBindTeacherChange(e: any) {
  const idx = e.detail.value
  bindTeacherIdx.value = idx
  bindTeacherId.value = teachers.value[idx]?.id || ''
}

async function handleSave() {
  if (!form.value.name.trim()) {
    uni.showToast({ title: '请输入班级名称', icon: 'none' })
    return
  }
  try {
    if (editingId.value) {
      await adminApi.updateClass(editingId.value, { name: form.value.name, grade: form.value.grade })
    } else {
      const data: any = { name: form.value.name, grade: form.value.grade }
      if (form.value.head_teacher_id) data.head_teacher_id = form.value.head_teacher_id
      await adminApi.createClass(data)
    }
    showFormModal.value = false
    uni.showToast({ title: editingId.value ? '更新成功' : '创建成功', icon: 'success' })
    fetchClasses()
  } catch (e: any) {
    uni.showToast({ title: e.message || '操作失败', icon: 'none' })
  }
}

async function handleBind() {
  if (!bindTeacherId.value) {
    uni.showToast({ title: '请选择班主任', icon: 'none' })
    return
  }
  try {
    await adminApi.bindClassTeacher(bindTarget.value.id, bindTeacherId.value)
    showBindModal.value = false
    uni.showToast({ title: '绑定成功', icon: 'success' })
    fetchClasses()
  } catch (e: any) {
    uni.showToast({ title: e.message || '绑定失败', icon: 'none' })
  }
}
</script>

<style scoped>
.content { flex: 1; }
.top-action { padding: 24rpx 32rpx 0; }
.class-grid { padding: 0 8rpx; }
.card-header { display: flex; align-items: center; gap: 12rpx; }
.card-meta { margin-top: 16rpx; }
.meta-line { display: flex; align-items: center; gap: 8rpx; margin-top: 6rpx; color: #999; }
.card-actions { display: flex; gap: 12rpx; margin-top: 20rpx; flex-wrap: wrap; }
.empty-state { display: flex; flex-direction: column; align-items: center; padding: 40rpx 0; }
.empty-emoji { color: #999; }
.empty-title { margin: 16rpx 0 8rpx; }
.modal-body { padding: 16rpx 0; }
.field-label { margin: 16rpx 0 8rpx; }
.grade-row { display: flex; gap: 12rpx; flex-wrap: wrap; }
.picker-trigger {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16rpx 20rpx;
  border: 1px solid #e0e0e0;
  border-radius: 8rpx;
  background: #fafafa;
}
.detail-info { margin-bottom: 20rpx; }
.detail-row { display: flex; align-items: center; gap: 12rpx; margin-bottom: 12rpx; }
.student-table { border: 1px solid #eee; border-radius: 8rpx; overflow: hidden; }
.table-header, .table-row { display: flex; padding: 12rpx 16rpx; }
.table-header { background: #f5f5f5; font-size: 24rpx; color: #666; font-weight: 600; }
.table-row { font-size: 24rpx; border-top: 1px solid #eee; }
.col { flex: 1; display: flex; align-items: center; }
.col-sid { flex: 1.2; }
.col-status { flex: 0.8; }
.table-empty { padding: 32rpx; text-align: center; }

@media screen and (min-width: 768px) {
  .class-grid { display: grid; grid-template-columns: repeat(2, 1fr); }
}
@media screen and (min-width: 1024px) {
  .class-grid { grid-template-columns: repeat(3, 1fr); }
}
</style>
