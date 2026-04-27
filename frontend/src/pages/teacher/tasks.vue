<template>
  <view class="page">
    <tm-navbar title="任务管理" :left-icon="true" />

    <scroll-view scroll-y class="content">
      <view class="layout">
        <!-- 发布表单 -->
        <view class="form-panel">
          <view class="section-header">
            <tm-text label="发布任务" :fontSize="30" :fontWeight="600" />
          </view>
          <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[32, 32, 32, 32]" :shadow="2">
            <!-- 学生选择 -->
            <view class="field">
              <tm-text label="学生" :fontSize="26" color="#666" />
              <picker :value="form.studentIdx" :range="studentNames" @change="onStudentChange">
                <view class="picker-box">
                  <text class="picker-text">{{ selectedStudentName || '请选择学生' }}</text>
                  <text class="picker-arrow">▼</text>
                </view>
              </picker>
            </view>
            <!-- 运动类型 -->
            <view class="field">
              <tm-text label="运动项目" :fontSize="26" color="#666" />
              <picker :value="form.exerciseIdx" :range="exerciseNames" @change="onExerciseChange">
                <view class="picker-box">
                  <text class="picker-text">{{ selectedExerciseName || '请选择项目' }}</text>
                  <text class="picker-arrow">▼</text>
                </view>
              </picker>
            </view>
            <!-- 任务标题 -->
            <view class="field">
              <tm-text label="任务标题" :fontSize="26" color="#666" />
              <tm-input v-model="form.title" placeholder="体能测试" />
            </view>
            <!-- 目标数量 -->
            <view class="field">
              <tm-text label="目标数量" :fontSize="26" color="#666" />
              <view class="target-row">
                <tm-input v-model="form.target_count" placeholder="30" type="number" style="flex:1" />
                <tm-tag v-if="selectedUnit" size="s" bgColor="primary">{{ selectedUnit }}</tm-tag>
              </view>
            </view>
            <!-- 截止日期 -->
            <view class="field">
              <tm-text label="截止日期" :fontSize="26" color="#666" />
              <picker mode="date" :value="form.deadline" @change="onDateChange">
                <view class="picker-box">
                  <text class="picker-text">{{ form.deadline || '请选择日期' }}</text>
                  <BaseIcon class="picker-arrow" name="calendar" :size="18" aria-hidden />
                </view>
              </picker>
            </view>
            <!-- 权重 -->
            <view class="field">
              <tm-text label="权重 (0.1-1.0)" :fontSize="26" color="#666" />
              <tm-input v-model="form.weight" placeholder="1.0" type="digit" />
            </view>

            <view style="height: 24rpx" />
            <tm-button block color="primary" :round="8" :loading="submitting" @click="handleSubmit">发布任务</tm-button>
          </tm-sheet>
        </view>

        <!-- 任务历史 -->
        <view class="history-panel">
          <view class="section-header" style="display:flex; justify-content:space-between; align-items:center;">
            <tm-text label="任务历史" :fontSize="30" :fontWeight="600" />
            <tm-button size="xs" skin="outlined" @click="loadTasks">刷新</tm-button>
          </view>
          <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]" :shadow="2">
            <view v-if="!tasks.length" style="padding: 48rpx; text-align: center; color: #999;">
              <tm-text label="暂无任务" :fontSize="26" color="#999" />
            </view>
            <tm-cell
              v-for="(task, i) in tasks"
              :key="task.id || i"
              :title="task.title || '未命名任务'"
              :showBottomBorder="i < tasks.length - 1"
              :link="false"
            >
              <template #avatar>
                <BaseIcon class="task-icon" name="file" :size="18" aria-hidden />
              </template>
              <template #right>
                <view class="task-meta">
                  <tm-tag size="xs" :bgColor="statusColor(task.status)">{{ statusText(task.status) }}</tm-tag>
                  <text class="task-detail">{{ task.exercise_type }} · {{ task.target_count }}{{ task.unit || '' }}</text>
                  <text class="task-date">{{ task.student_name || '' }} · {{ formatDate(task.created_at) }}</text>
                </view>
              </template>
            </tm-cell>
          </tm-sheet>
        </view>
      </view>

      <view style="height: 60rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
// BE-01: 模块已弃用（v1.35），路径迁至 _deprecated/，待 PG-01~12 重写时移除
import { teacherApi } from '@/api/_deprecated/teacher'
import BaseIcon from '@/components/_base/Icon.vue'

const students = ref<any[]>([])
const exercises = ref<any[]>([])
const tasks = ref<any[]>([])
const submitting = ref(false)

const form = ref({
  title: '体能测试',
  studentIdx: 0,
  exerciseIdx: 0,
  target_count: '',
  deadline: '',
  weight: '1.0',
})

const studentNames = computed(() => ['全部学生', ...students.value.map((s: any) => s.name || s.student_id)])
const exerciseNames = computed(() => exercises.value.map((e: any) => e.name))
const selectedStudentName = computed(() => {
  if (form.value.studentIdx === 0) return '全部学生'
  return students.value[form.value.studentIdx - 1]?.name || ''
})
const selectedExerciseName = computed(() => exercises.value[form.value.exerciseIdx]?.name || '')
const selectedUnit = computed(() => exercises.value[form.value.exerciseIdx]?.unit || '')

function onStudentChange(e: any) { form.value.studentIdx = Number(e.detail.value) }
function onExerciseChange(e: any) { form.value.exerciseIdx = Number(e.detail.value) }
function onDateChange(e: any) { form.value.deadline = e.detail.value }

function statusColor(s: string) {
  if (s === 'completed') return 'green'
  if (s === 'expired') return 'red'
  return 'orange'
}
function statusText(s: string) {
  if (s === 'completed') return '已完成'
  if (s === 'expired') return '已过期'
  return '进行中'
}
function formatDate(d: string) {
  if (!d) return ''
  return d.slice(0, 10)
}

async function loadTasks() {
  try {
    const res = await teacherApi.getTasks()
    tasks.value = Array.isArray(res) ? res : (res as any)?.tasks || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
}

async function handleSubmit() {
  const ex = exercises.value[form.value.exerciseIdx]
  if (!ex) {
    uni.showToast({ title: '请选择运动项目', icon: 'none' })
    return
  }
  const count = parseInt(form.value.target_count)
  if (!count || count <= 0) {
    uni.showToast({ title: '请输入目标数量', icon: 'none' })
    return
  }
  submitting.value = true
  try {
    const data: any = {
      title: form.value.title || '体能测试',
      exercise_type: ex.name,
      target_count: count,
      weight: parseFloat(form.value.weight) || 1.0,
    }
    if (form.value.studentIdx > 0) {
      data.student_id = students.value[form.value.studentIdx - 1]?.id
    }
    if (form.value.deadline) data.deadline = form.value.deadline
    if (ex.unit) data.unit = ex.unit

    await teacherApi.createTask(data)
    uni.showToast({ title: '发布成功', icon: 'success' })
    form.value.target_count = ''
    form.value.deadline = ''
    loadTasks()
  } catch (_) {
    uni.showToast({ title: '发布失败', icon: 'none' })
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    const [s, e] = await Promise.all([teacherApi.getStudents(), teacherApi.getExerciseTypes()])
    students.value = Array.isArray(s) ? s : (s as any)?.students || []
    exercises.value = Array.isArray(e) ? e : (e as any)?.exercise_types || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
  loadTasks()
})
</script>

<style scoped>
.content { height: calc(100vh - 100rpx); }
.section-header { padding: 24rpx 32rpx 12rpx; }

.field { margin-bottom: 24rpx; }
.field > :first-child { margin-bottom: 8rpx; }
.target-row { display: flex; align-items: center; gap: 16rpx; }

.picker-box {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16rpx 20rpx;
  background: #f8f8f8;
  border-radius: 8rpx;
  border: 1px solid #e5e5e5;
}
.picker-text { font-size: 14px; color: #333; }
.picker-arrow { font-size: 12px; color: #999; }

.task-meta {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4rpx;
}
.task-detail { font-size: 12px; color: #666; }
.task-date { font-size: 11px; color: #999; }

.layout { display: flex; flex-direction: column; }

@media screen and (min-width: 768px) {
  .page { max-width: 1000px; margin: 0 auto; }
  .layout { flex-direction: row; gap: 0; }
  .form-panel { flex: 1; }
  .history-panel { flex: 1; }
}
</style>
