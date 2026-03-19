<template>
  <div class="task-assign-page">
    <header class="page-header">
      <div>
        <h1 class="page-title">定向发布任务</h1>
        <p class="page-subtitle">选择学生与设备并下发精准评测任务</p>
      </div>
    </header>

    <div v-if="loadError" class="alert alert-warning">
      <svg class="alert-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
      <span>{{ loadError }}</span>
    </div>
    <div v-if="exerciseWarning" class="alert alert-warning">
      <svg class="alert-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
      <span>{{ exerciseWarning }}</span>
    </div>
    <div v-if="publishError" class="alert alert-danger">
      <svg class="alert-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
      <span>{{ publishError }}</span>
    </div>
    <div v-if="publishSuccess" class="alert alert-success">
      <svg class="alert-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
      <span>{{ publishSuccess }}</span>
    </div>

    <div class="dashboard-grid">
      <!-- Left Column: Forms -->
      <div class="config-column">
        <!-- Card 1: Target Setup -->
        <section class="module-card">
          <div class="card-header">
            <div class="card-icon setup-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
            </div>
            <div class="card-title-group">
              <h2 class="card-title">1. 分配目标对象</h2>
              <p class="card-desc">选择要下发任务的学生和对于设备</p>
            </div>
          </div>
          <div class="card-body">
            <div class="form-row">
              <div class="form-group">
                <label>目标学生 <span class="required">*</span></label>
                <div class="select-wrapper">
                  <select v-model="form.user_id" :disabled="studentsLoading || studentOptions.length === 0">
                    <option value="">{{ studentsLoading ? '正在加载学生...' : '请选择学生' }}</option>
                    <option v-for="student in studentOptions" :key="student.value" :value="student.value">{{ student.label }}</option>
                  </select>
                  <svg class="select-arrow" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" /></svg>
                </div>
                <!-- <p class="field-hint">{{ studentHint }}</p> -->
              </div>

              <div class="form-group">
                <label>目标设备 <span class="required">*</span></label>
                <div class="select-wrapper">
                  <select v-model="form.device_id" :disabled="!form.user_id || deviceLoading || deviceOptions.length === 0">
                    <option value="">{{ devicePlaceholder }}</option>
                    <option v-for="device in deviceOptions" :key="device.value" :value="device.value">{{ device.label }}</option>
                  </select>
                  <svg class="select-arrow" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" /></svg>
                </div>
                <!-- <p class="field-hint">{{ deviceHint }}</p> -->
              </div>
            </div>

            <!-- Selection highlight -->
            <div v-if="selectedStudent || selectedDevice" class="selection-summary">
              <div v-if="selectedStudent" class="summary-card">
                <div class="summary-icon"><svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" /></svg></div>
                <div class="summary-info">
                  <span class="summary-label">已选学生</span>
                  <strong>{{ selectedStudent.name }}</strong>
                  <span class="meta">{{ selectedStudent.meta }}</span>
                </div>
              </div>
              <div v-if="selectedDevice" class="summary-card device-card">
                <div class="summary-icon"><svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 18h.01M8 21h8a2 2 0 002-2V5a2 2 0 00-2-2H8a2 2 0 00-2 2v14a2 2 0 002 2z" /></svg></div>
                <div class="summary-info">
                  <span class="summary-label">已选设备</span>
                  <strong>{{ selectedDevice.name }}</strong>
                  <span class="meta status-dot-wrap">
                    <span class="dot" :class="selectedDevice.statusLabel === 'online' ? 'online' : 'offline'"></span>
                    {{ selectedDevice.statusLabel === 'online' ? '在线' : (selectedDevice.statusLabel === 'offline' ? '离线' : '当前状态: ' + selectedDevice.statusLabel) }}
                  </span>
                </div>
              </div>
            </div>
            
            <p v-if="!selectedStudent" class="field-hint mt-2"><svg class="inline-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>{{ studentHint }}</p>
            <p v-else-if="!selectedDevice" class="field-hint mt-2"><svg class="inline-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>{{ deviceHint }}</p>
          </div>
        </section>

        <!-- Card 2: Task Details -->
        <section class="module-card">
          <div class="card-header">
            <div class="card-icon task-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-3 7h3m-3 4h3m-6-4h.01M9 16h.01" /></svg>
            </div>
            <div class="card-title-group">
              <h2 class="card-title">2. 配置任务详情</h2>
              <p class="card-desc">设置运动类型与指标要求</p>
            </div>
          </div>
          <div class="card-body">
            <div class="form-group">
              <label>任务标题 <span class="required">*</span></label>
              <input class="modern-input" v-model="form.title" type="text" placeholder="例如：第一周体能测试" />
            </div>

            <div class="form-row">
              <div class="form-group">
                <label>截止日期 <span class="required">*</span></label>
                <input class="modern-input" v-model="form.deadline" type="date" />
              </div>

              <div class="form-group">
                <label>运动类型 <span class="required">*</span></label>
                <div class="select-wrapper">
                  <select v-model="form.exercise_type">
                    <option value="">{{ exerciseLoading ? '正在加载...' : '请选择运动类型' }}</option>
                    <option v-for="et in exerciseTypeOptions" :key="et.value" :value="et.value">{{ et.label }}</option>
                  </select>
                  <svg class="select-arrow" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7" /></svg>
                </div>
              </div>
            </div>

            <div class="form-row">
              <div class="form-group">
                <label>目标数值 <span class="required">*</span></label>
                <div class="input-with-unit">
                  <input class="modern-input pr-12" v-model.number="form.target_count" type="number" min="1" placeholder="30" />
                  <span class="unit-badge">{{ currentUnit }}</span>
                </div>
              </div>

              <div class="form-group">
                <label>权重 <span class="hint-text">(0.1 - 1)</span></label>
                <input class="modern-input" v-model.number="form.weight" type="number" min="0.1" max="1" step="0.1" />
              </div>
            </div>

            <div class="form-actions mt-4">
              <button class="btn-primary" @click="publishTask" :disabled="submitting || !canSubmit">
                <svg v-if="submitting" class="spinner" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
                <svg v-else class="btn-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" /></svg>
                <span>{{ submitting ? '正在分配任务...' : '确认发至设备' }}</span>
              </button>
            </div>
          </div>
        </section>
      </div>

      <!-- Right Column: History -->
      <div class="history-column">
        <!-- Card 3: Task History -->
        <section class="module-card history-card">
          <div class="card-header border-bottom">
            <div class="card-title-group">
              <h2 class="card-title">近期任务记录</h2>
              <p class="card-desc">已分配的运动任务追踪</p>
            </div>
            <button class="icon-btn" @click="fetchPendingTasks" title="刷新列表">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" :class="{'spinning': taskLoading}"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" /></svg>
            </button>
          </div>
          
          <div class="card-body no-padding scrollable-list">
            <div v-if="taskLoading && pendingTaskList.length === 0" class="state-container">
              <svg class="spinner lg text-indigo" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
              <p>正在同步数据...</p>
            </div>
            <div v-else-if="pendingTaskList.length === 0" class="state-container empty">
              <div class="empty-icon">
                <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4" /></svg>
              </div>
              <p>暂无已发布的任务记录</p>
            </div>

            <div v-else class="tasks-list">
              <div v-for="task in pendingTaskList" :key="task.task_id || task.id" class="task-item">
                <div class="task-info-main">
                  <div class="task-header-row">
                    <h3 class="task-title">{{ task.title || '运动任务' }}</h3>
                    <span class="status-badge" :class="task.statusClass">
                      <span class="dot" v-if="task.statusClass !== 'unknown'"></span>
                      {{ task.statusLabel }}
                    </span>
                  </div>
                  <div class="task-metrics">
                    <span class="metric"><svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>{{ task.exerciseLabel }}</span>
                    <span class="metric highlight">🎯 {{ task.targetDisplay }}</span>
                    <span class="metric"><svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>{{ task.deadlineDisplay }}</span>
                  </div>
                </div>
                <div class="task-info-sub">
                  <div class="sub-row">
                    <span class="label">学生</span>
                    <span class="value">{{ task.userLabel }}</span>
                  </div>
                  <div class="sub-row">
                    <span class="label">设备</span>
                    <span class="value hardware-font">{{ task.deviceLabel }}</span>
                  </div>
                  <div class="sub-row date">
                    {{ task.createdLabel }} 创建
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { apiGet, apiPost } from '../../api/realApi'

const exerciseTypeOptions = ref([])
const studentOptions = ref([])
const deviceOptions = ref([])
const exerciseLoading = ref(false)
const studentsLoading = ref(false)
const deviceLoading = ref(false)
const submitting = ref(false)
const taskLoading = ref(false)
const loadError = ref('')
const exerciseWarning = ref('')
const publishError = ref('')
const publishSuccess = ref('')
const pendingTaskList = ref([])

function formatDateInput(date) {
  const year = date.getFullYear()
  const month = `${date.getMonth() + 1}`.padStart(2, '0')
  const day = `${date.getDate()}`.padStart(2, '0')
  return `${year}-${month}-${day}`
}

function defaultDeadline() {
  const nextWeek = new Date()
  nextWeek.setDate(nextWeek.getDate() + 7)
  return formatDateInput(nextWeek)
}

function setExerciseOptions(options) {
  exerciseTypeOptions.value = options
  if (!exerciseTypeOptions.value.some((item) => item.value === form.value.exercise_type)) {
    form.value.exercise_type = exerciseTypeOptions.value[0]?.value || ''
  }
}

const form = ref({
  user_id: '',
  device_id: '',
  title: '第一周体能测试',
  deadline: defaultDeadline(),
  exercise_type: '',
  target_count: 30,
  weight: 1
})

const currentUnit = computed(() => {
  const exercise = exerciseTypeOptions.value.find((item) => item.value === form.value.exercise_type)
  return exercise ? exercise.unit : '个'
})

const selectedStudent = computed(() => {
  return studentOptions.value.find((item) => item.value === form.value.user_id) || null
})

const selectedDevice = computed(() => {
  return deviceOptions.value.find((item) => item.value === form.value.device_id) || null
})

const studentHint = computed(() => {
  if (studentsLoading.value) return '正在同步教师可管理的学生列表。'
  if (!selectedStudent.value) return '先选择学生，系统会自动去查询该学生已绑定的设备。'
  return selectedStudent.value.meta || `学生 ID：${selectedStudent.value.value}`
})

const devicePlaceholder = computed(() => {
  if (!form.value.user_id) return '请先选择学生'
  if (deviceLoading.value) return '正在加载设备...'
  if (deviceOptions.value.length === 0) return '该学生暂无已绑定设备'
  return '请选择设备'
})

const deviceHint = computed(() => {
  if (!form.value.user_id) return '设备列表会跟随学生变化。'
  if (deviceLoading.value) return '正在根据学生查询设备列表。'
  if (!selectedDevice.value) return deviceOptions.value.length > 0 ? '请选择任务要下发到的设备。' : '当前学生还没有可用设备。'
  return `当前设备状态：${selectedDevice.value.statusLabel}`
})

const canSubmit = computed(() => {
  return Boolean(
    form.value.user_id &&
    form.value.device_id &&
    form.value.title.trim() &&
    form.value.deadline &&
    form.value.exercise_type &&
    Number(form.value.target_count) > 0
  )
})

function normalizeStudentOption(student) {
  const value = String(student.id || student.studentId || '')
  const loginAccount = student.studentId && student.studentId !== value ? `登录账号：${student.studentId}` : ''
  const meta = [student.className, student.parentName, loginAccount].filter(Boolean).join(' · ')
  return {
    value,
    name: student.name || value,
    label: student.name ? `${student.name}（${value}）` : value,
    meta
  }
}

function normalizeDeviceOption(device) {
  const status = device.online_status || device.status || 'unknown'
  return {
    value: String(device.device_id || ''),
    name: device.device_name || device.device_id || '未命名设备',
    label: device.device_name ? `${device.device_name}（${device.device_id}）` : (device.device_id || '未命名设备'),
    statusLabel: status
  }
}

function normalizeTask(task) {
  const exercises = Array.isArray(task.exercises) ? task.exercises : []
  const firstExercise = exercises[0] || {}
  const exerciseType = task.exercise_type || firstExercise.type || '未配置运动'
  const matchedExercise = exerciseTypeOptions.value.find((item) => item.value === exerciseType)
  const target = task.target_count ?? firstExercise.target ?? '-'
  const unit = task.unit || firstExercise.unit || matchedExercise?.unit || ''
  const rawStatus = String(task.status || 'unknown')

  return {
    ...task,
    exerciseLabel: matchedExercise?.label || exerciseType,
    targetDisplay: target === '-' ? '-' : `${target}${unit}`,
    deadlineDisplay: task.deadline || '-',
    createdLabel: task.created_at || task.createdAt || '-',
    userLabel: task.user_name || task.user_id || '未分配',
    deviceLabel: task.device_name || task.device_id || '未分配',
    statusLabel: rawStatus,
    statusClass: rawStatus.toLowerCase()
  }
}

async function fetchExerciseTypes() {
  exerciseLoading.value = true
  exerciseWarning.value = ''
  try {
    const res = await apiGet('/api/teacher/exercise-types')
    if (res.code !== 200) {
      setExerciseOptions([])
      exerciseWarning.value = res.message || '未获取到后端运动库，请联系后端检查教师运动项目接口'
      return
    }

    const list = res.data?.exercises || res.data || []
    const activeList = list.filter((item) => item.status === 'active' || !item.status)
    if (activeList.length === 0) {
      setExerciseOptions([])
      exerciseWarning.value = '后端运动库当前没有可用项目，请先维护运动项目数据后再发布任务'
      return
    }

    setExerciseOptions(activeList.map((item) => ({
      value: item.name,
      label: item.name,
      unit: item.unit || '个'
    })))
  } catch (err) {
    setExerciseOptions([])
    if (err.status === 403) {
      exerciseWarning.value = '当前教师账号无权读取后端运动库，请联系后端开放教师只读权限'
      return
    }
    exerciseWarning.value = err.message || '后端运动库加载失败，请稍后重试'
  } finally {
    exerciseLoading.value = false
  }
}

async function fetchStudents() {
  studentsLoading.value = true
  try {
    const res = await apiGet('/api/teacher/students')
    if (res.code !== 200) {
      loadError.value = res.message || '学生列表加载失败'
      return
    }

    const list = Array.isArray(res.data) ? res.data : []
    studentOptions.value = list.map(normalizeStudentOption).filter((item) => item.value)
  } catch (err) {
    loadError.value = err.message || '学生列表加载失败'
  } finally {
    studentsLoading.value = false
  }
}

async function fetchDevicesByUser(userId) {
  if (!userId) {
    deviceOptions.value = []
    form.value.device_id = ''
    return
  }

  deviceLoading.value = true
  try {
    const res = await apiGet(`/api/device/by-user?user_id=${encodeURIComponent(userId)}`)
    if (res.code !== 200) {
      loadError.value = res.message || '设备列表加载失败'
      deviceOptions.value = []
      return
    }

    const list = Array.isArray(res.data?.devices) ? res.data.devices : []
    deviceOptions.value = list.map(normalizeDeviceOption).filter((item) => item.value)

    if (!deviceOptions.value.some((item) => item.value === form.value.device_id)) {
      form.value.device_id = deviceOptions.value.length === 1 ? deviceOptions.value[0].value : ''
    }
  } catch (err) {
    deviceOptions.value = []
    loadError.value = err.message || '设备列表加载失败'
  } finally {
    deviceLoading.value = false
  }
}

async function fetchPendingTasks() {
  taskLoading.value = true
  try {
    const res = await apiGet('/api/teacher/tasks?limit=50')
    if (res.code !== 200) {
      loadError.value = res.message || '任务列表加载失败'
      return
    }

    const rawData = res.data
    const tasks = Array.isArray(rawData) ? rawData : (rawData.tasks || rawData.list || [])
    pendingTaskList.value = tasks.map(normalizeTask)
  } catch (err) {
    loadError.value = err.message || '任务列表加载失败'
  } finally {
    taskLoading.value = false
  }
}

function resetTaskFields() {
  form.value = {
    ...form.value,
    title: '第一周体能测试',
    deadline: defaultDeadline(),
    target_count: 30,
    weight: 1
  }
}

async function publishTask() {
  if (!canSubmit.value) return

  submitting.value = true
  publishError.value = ''
  publishSuccess.value = ''

  try {
    const payload = {
      title: form.value.title.trim(),
      deadline: form.value.deadline,
      user_id: form.value.user_id,
      device_id: form.value.device_id,
      exercises: [
        {
          type: form.value.exercise_type,
          target: Number(form.value.target_count),
          unit: currentUnit.value,
          weight: Number(form.value.weight) || 1
        }
      ]
    }

    const res = await apiPost('/api/teacher/assign_task', payload)
    if (res.code !== 200) {
      publishError.value = res.message || '任务发布失败'
      return
    }

    publishSuccess.value = `已向 ${selectedStudent.value?.name || form.value.user_id} 的设备下发任务。`
    resetTaskFields()
    await fetchPendingTasks()
  } catch (err) {
    publishError.value = err.message || '任务发布失败'
  } finally {
    submitting.value = false
  }
}

watch(
  () => form.value.user_id,
  async (newUserId, oldUserId) => {
    if (newUserId === oldUserId) return
    publishError.value = ''
    publishSuccess.value = ''
    form.value.device_id = ''
    await fetchDevicesByUser(newUserId)
  }
)

onMounted(async () => {
  loadError.value = ''
  await Promise.all([fetchExerciseTypes(), fetchStudents()])
  await fetchPendingTasks()
})
</script>

<style scoped>
.task-assign-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
  max-width: 1440px;
  margin: 0 auto;
}

/* Typography & Header */
.page-header {
  margin-bottom: 8px;
}
.page-title {
  margin: 0 0 6px;
  color: #0F172A;
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.page-subtitle {
  margin: 0;
  color: #64748B;
  font-size: 15px;
}

/* Alerts */
.alert {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 4px;
}
.alert-icon {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
}
.alert-warning {
  background: #FFFBEB;
  color: #B45309;
  border: 1px solid #FEF3C7;
}
.alert-danger {
  background: #FEF2F2;
  color: #B91C1C;
  border: 1px solid #FEE2E2;
}
.alert-success {
  background: #ECFDF5;
  color: #047857;
  border: 1px solid #D1FAE5;
}

/* Layout Grid */
.dashboard-grid {
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 4fr);
  gap: 24px;
  align-items: start;
}
.config-column {
  display: flex;
  flex-direction: column;
  gap: 24px;
}
.history-column {
  position: sticky;
  top: 24px;
}

/* Module Cards */
.module-card {
  background: #FFFFFF;
  border-radius: 16px;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -2px rgba(0, 0, 0, 0.05);
  border: 1px solid #F1F5F9;
  overflow: hidden;
  transition: box-shadow 0.2s ease;
}
.module-card:hover {
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05), 0 4px 6px -4px rgba(0, 0, 0, 0.05);
}
.card-header {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 20px 24px;
  background: #FAFAF9;
  border-bottom: 1px solid #F1F5F9;
}
.card-header.border-bottom {
  justify-content: space-between;
  align-items: center;
}
.card-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  flex-shrink: 0;
}
.card-icon svg {
  width: 20px;
  height: 20px;
}
.setup-icon {
  background: linear-gradient(135deg, #6366F1 0%, #4F46E5 100%);
  box-shadow: 0 4px 10px -2px rgba(99, 102, 241, 0.3);
}
.task-icon {
  background: linear-gradient(135deg, #14B8A6 0%, #0D9488 100%);
  box-shadow: 0 4px 10px -2px rgba(20, 184, 166, 0.3);
}
.card-title-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.card-title {
  margin: 0;
  color: #0F172A;
  font-size: 16px;
  font-weight: 600;
}
.card-desc {
  margin: 0;
  color: #64748B;
  font-size: 13px;
}
.card-body {
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}
.card-body.no-padding {
  padding: 0;
}
.scrollable-list {
  max-height: 600px;
  overflow-y: auto;
}

/* Forms */
.form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
.form-group {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
label {
  color: #334155;
  font-size: 13px;
  font-weight: 600;
}
.required {
  color: #EF4444;
}
.hint-text {
  color: #94A3B8;
  font-weight: 400;
}

.modern-input, .select-wrapper {
  position: relative;
  width: 100%;
}
.modern-input, .select-wrapper select {
  width: 100%;
  box-sizing: border-box;
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  color: #0F172A;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 14px;
  transition: all 0.2s ease;
  outline: none;
  box-shadow: 0 1px 2px 0 rgba(0, 0, 0, 0.02);
}
.modern-input:focus, .select-wrapper select:focus {
  border-color: #6366F1;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
}
.select-wrapper select {
  appearance: none;
  padding-right: 36px;
  cursor: pointer;
}
.select-wrapper select:disabled, .modern-input:disabled {
  background: #F8FAFC;
  color: #94A3B8;
  cursor: not-allowed;
}
.select-arrow {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  width: 16px;
  height: 16px;
  color: #94A3B8;
  pointer-events: none;
}
.pr-12 { padding-right: 48px; }

.input-with-unit {
  position: relative;
  display: flex;
  align-items: center;
}
.unit-badge {
  position: absolute;
  right: 12px;
  color: #64748B;
  font-size: 13px;
  font-weight: 500;
  background: #F1F5F9;
  padding: 2px 6px;
  border-radius: 4px;
}

.field-hint {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  color: #64748B;
  font-size: 12px;
  line-height: 1.5;
}
.mt-2 { margin-top: 8px; }
.mt-4 { margin-top: 16px; }
.inline-icon {
  width: 14px;
  height: 14px;
  flex-shrink: 0;
  margin-top: 2px;
  color: #94A3B8;
}

/* Selection Summary */
.selection-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-top: 4px;
}
.summary-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  background: linear-gradient(135deg, #F8FAFC 0%, #EEF2FF 100%);
  border: 1px solid #E0E7FF;
  border-radius: 12px;
}
.summary-card.device-card {
  background: linear-gradient(135deg, #F8FAFC 0%, #F0FDF4 100%);
  border: 1px solid #DCFCE7;
}
.summary-icon {
  width: 36px;
  height: 36px;
  background: white;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #6366F1;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
  flex-shrink: 0;
}
.device-card .summary-icon {
  color: #10B981;
}
.summary-icon svg {
  width: 20px;
  height: 20px;
}
.summary-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  overflow: hidden;
}
.summary-label {
  color: #64748B;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.summary-info strong {
  color: #0F172A;
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.summary-info .meta {
  color: #475569;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.status-dot-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

/* Buttons */
.form-actions {
  display: flex;
  justify-content: flex-end;
}
.btn-primary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 24px;
  border: none;
  border-radius: 10px;
  background: #0F172A;
  color: white;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.2);
}
.btn-primary:hover:not(:disabled) {
  background: #1E293B;
  transform: translateY(-1px);
  box-shadow: 0 6px 8px -1px rgba(15, 23, 42, 0.3);
}
.btn-primary:active:not(:disabled) {
  transform: translateY(0);
}
.btn-primary:disabled {
  background: #94A3B8;
  cursor: not-allowed;
  box-shadow: none;
}
.btn-icon { width: 18px; height: 18px; }

.icon-btn {
  background: none;
  border: none;
  color: #64748B;
  cursor: pointer;
  padding: 8px;
  border-radius: 8px;
  transition: all 0.2s;
  display: flex;
  align-items: center;
  justify-content: center;
}
.icon-btn:hover {
  background: #F1F5F9;
  color: #0F172A;
}
.icon-btn svg { width: 18px; height: 18px; }
.spinning { animation: spin 1s linear infinite; }

/* Spinners & States */
.spinner {
  width: 18px;
  height: 18px;
  animation: spin 1s linear infinite;
}
.spinner.lg { width: 32px; height: 32px; }
.text-indigo { color: #6366F1; }
@keyframes spin { 100% { transform: rotate(360deg); } }
.opacity-25 { opacity: 0.25; }
.opacity-75 { opacity: 0.75; }

.state-container {
  padding: 48px 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  color: #64748B;
  text-align: center;
}
.empty-icon {
  width: 56px;
  height: 56px;
  background: #F8FAFC;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94A3B8;
}
.empty-icon svg { width: 28px; height: 28px; }

/* Tasks List */
.tasks-list {
  display: flex;
  flex-direction: column;
}
.task-item {
  padding: 20px 24px;
  border-bottom: 1px solid #F1F5F9;
  transition: background 0.2s;
}
.task-item:last-child {
  border-bottom: none;
}
.task-item:hover {
  background: #F8FAFC;
}
.task-info-main {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 12px;
}
.task-header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.task-title {
  margin: 0;
  font-size: 15px;
  color: #0F172A;
  font-weight: 600;
  line-height: 1.4;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.status-badge.created {
  background: #F0FDF4;
  color: #166534;
  border: 1px solid #DCFCE7;
}
.status-badge.created .dot { background: #22C55E; }
.status-badge.pending {
  background: #EFF6FF;
  color: #1E40AF;
  border: 1px solid #DBEAFE;
}
.status-badge.pending .dot { background: #3B82F6; }
.status-badge.unknown {
  background: #F1F5F9;
  color: #475569;
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
.dot.online { background: #10B981; }
.dot.offline { background: #94A3B8; }

.task-metrics {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
}
.metric {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #475569;
}
.metric svg { width: 14px; height: 14px; color: #94A3B8; }
.metric.highlight {
  font-weight: 600;
  color: #0F172A;
  background: #F1F5F9;
  padding: 2px 8px;
  border-radius: 6px;
}

.task-info-sub {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
  padding-top: 12px;
  border-top: 1px dashed #E2E8F0;
  font-size: 12px;
}
.sub-row {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.sub-row.date {
  grid-column: 1 / -1;
  color: #94A3B8;
  flex-direction: row;
  justify-content: flex-end;
}
.sub-row .label { color: #64748B; font-weight: 500;}
.sub-row .value { color: #334155; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hardware-font { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; letter-spacing: -0.02em; }

@media (max-width: 1024px) {
  .dashboard-grid {
    grid-template-columns: 1fr;
  }
  .history-column {
    position: static;
  }
}

@media (max-width: 640px) {
  .form-row { grid-template-columns: 1fr; }
  .task-info-sub { grid-template-columns: 1fr; }
  .card-header { padding: 16px; }
  .card-body { padding: 16px; }
}
</style>
