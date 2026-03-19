<template>
  <div class="dashboard-container">
    <!-- PC Sidebar Navigation -->
    <aside class="pc-sidebar">
      <div class="sidebar-header">
        <div class="logo">🐶 PuppyFit</div>
      </div>
      <nav class="sidebar-nav">
        <div 
          :class="['nav-item', { active: currentView === 'home' }]"
          @click="currentView = 'home'"
        >
          <span class="icon">🏠</span>
          <span class="label">首页</span>
        </div>
        <div 
          :class="['nav-item', { active: currentView === 'tasks' }]"
          @click="currentView = 'tasks'"
        >
          <span class="icon">📝</span>
          <span class="label">任务列表</span>
        </div>
        <div 
          :class="['nav-item', { active: currentView === 'voice' }]"
          @click="currentView = 'voice'"
        >
          <span class="icon">🎙️</span>
          <span class="label">语音</span>
        </div>

        <div 
          :class="['nav-item', { active: currentView === 'profile' }]"
          @click="currentView = 'profile'"
        >
          <span class="icon">👤</span>
          <span class="label">个人中心</span>
        </div>
      </nav>
      <div class="sidebar-footer">
        <!-- 设备状态卡片 -->
        <div v-if="boundDevices.length > 0" class="device-status-card" @click="currentView = 'profile'">
          <div class="device-dot" :class="primaryDeviceOnline ? 'online' : 'offline'"></div>
          <div class="device-brief">
            <span class="device-brief-name">{{ primaryDevice?.device_name }}</span>
            <span class="device-brief-status">{{ primaryDeviceOnline ? '在线' : '离线' }}<template v-if="primaryDevice?.battery != null"> · 🔋{{ primaryDevice.battery }}%</template></span>
          </div>
        </div>
        <div class="user-info">
          <div class="avatar">S</div>
          <span class="username">{{ user?.name || '同学' }}</span>
        </div>
      </div>
    </aside>

    <!-- Main Content Area -->
    <main class="main-content">
      <div class="content-wrapper">
        <Voice v-if="currentView === 'voice'" />
        
        <!-- Profile View -->
        <Profile v-else-if="currentView === 'profile'" @device-bound="fetchDashboardDevices" />

        <!-- Tasks View (Original Default) -->
        <template v-else-if="currentView === 'tasks'">
          <header class="page-header">
            <div class="view-toggle">
              <button 
                :class="['toggle-btn', { active: taskViewMode === 'calendar' }]"
                @click="taskViewMode = 'calendar'"
              >
                日历视图
              </button>
              <button 
                :class="['toggle-btn', { active: taskViewMode === 'all' }]"
                @click="taskViewMode = 'all'"
              >
                全部任务
              </button>
            </div>
          </header>

          <div v-if="deviceError" class="feedback-banner">{{ deviceError }}</div>
          <div v-if="taskError" class="feedback-banner warning">{{ taskError }}</div>

          <!-- Calendar Week Slider (Only in calendar mode) -->
          <div class="calendar-slider" v-if="taskViewMode === 'calendar'">
            <div class="calendar-header">
              <h2>{{ currentMonthStr }}</h2>
              <div class="calendar-actions">
                <button @click="changeWeek(-1)" class="icon-btn">←</button>
                <button @click="resetToToday" class="today-btn">今天</button>
                <button @click="changeWeek(1)" class="icon-btn">→</button>
              </div>
            </div>
            <div class="week-days">
              <div 
                v-for="(day, index) in weekDays" 
                :key="index"
                :class="['day-item', { 
                  active: selectedDate === day.fullDate,
                  'is-today': isToday(day.fullDate)
                }]"
                @click="selectedDate = day.fullDate"
              >
                <span class="day-name">{{ day.name }}</span>
                <div class="day-number-wrapper">
                  <span class="day-number">{{ day.number }}</span>
                  <div class="task-dots" v-if="hasTasksOnDate(day.fullDate)">
                    <div class="dot pending-dot" v-if="getTaskCountOnDate(day.fullDate, 'pending') > 0"></div>
                    <div class="dot completed-dot" v-if="getTaskCountOnDate(day.fullDate, 'completed') > 0"></div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Selected Date Tasks -->
          <div class="daily-tasks">
            <template v-if="taskViewMode === 'calendar'">
              <h3 class="daily-title">
                {{ isToday(selectedDate) ? '今日任务' : selectedDate + ' 任务' }}
              </h3>
              <div v-if="loading" class="loading">加载中...</div>
              <div v-else-if="filteredPendingTasks.length === 0 && filteredCompletedTasks.length === 0" class="empty-text">
                <div class="empty-icon">🏖️</div>
                这一天没有任务记录
              </div>
            </template>
            <template v-else>
              <div class="all-tasks-header" v-if="!loading">
                <div class="filter-tabs">
                  <button 
                    :class="['filter-tab', { active: allTasksFilter === 'pending' }]"
                    @click="allTasksFilter = 'pending'"
                  >待办 ({{ pendingTasks.length }})</button>
                  <button 
                    :class="['filter-tab', { active: allTasksFilter === 'completed' }]"
                    @click="allTasksFilter = 'completed'"
                  >已完成 ({{ completedTasks.length }})</button>
                </div>
              </div>
              
              <div v-if="loading" class="loading">加载中...</div>
              <div v-else-if="filteredPendingTasks.length === 0 && filteredCompletedTasks.length === 0" class="empty-text">
                <div class="empty-icon">📭</div>
                暂无相关任务记录
              </div>
            </template>
            
            <div v-if="!loading && paginatedTasks.length > 0" class="records-list">
              <template v-for="item in paginatedTasks" :key="item.id">
                
                <!-- Pending Task Row -->
                <div 
                  v-if="item.type === 'pending'"
                  class="list-row-item pending-row"
                  @click="openModal(item.data, 'pending')"
                >
                  <div class="row-left">
                    <div class="row-icon pending-bg">📌</div>
                    <div class="row-info">
                      <h3>{{ item.data.title }}</h3>
                      <p class="date"><span class="tiny-icon">⏱️</span> 截止: {{ item.data.deadline }}</p>
                    </div>
                  </div>
                  <div class="row-right">
                    <div class="row-badge pending-badge"><span class="tiny-icon">🔥</span> {{ item.data.exercises?.length || 0 }} 项运动</div>
                    <div class="row-action">去完成 <span class="action-arrow">→</span></div>
                  </div>
                </div>

                <!-- Completed Task Row -->
                <div 
                  v-else-if="item.type === 'completed'"
                  class="list-row-item completed-row"
                  @click="openModal(item.data, 'completed')"
                >
                  <div class="row-left">
                    <div class="row-icon completed-bg">🏅</div>
                    <div class="row-info">
                      <h3>{{ item.data.taskTitle }}</h3>
                      <p class="date"><span class="tiny-icon">✔️</span> 完成于: {{ item.data.completedAt }}</p>
                    </div>
                  </div>
                  <div class="row-right">
                    <div class="row-score">总计 <span>{{ item.data.totalScore }}</span> 分</div>
                    <div class="row-action completed-action">查看成绩 <span class="action-arrow">→</span></div>
                  </div>
                </div>

              </template>
            </div>

            <!-- Pagination Controls -->
            <div class="pagination-wrapper" v-if="taskViewMode === 'all' && totalPages > 1">
              <button 
                class="page-btn" 
                :disabled="currentPage === 1" 
                @click="changePage(currentPage - 1)">
                上一页
              </button>
              <span class="page-info">第 {{ currentPage }} 页 / 共 {{ totalPages }} 页</span>
              <button 
                class="page-btn" 
                :disabled="currentPage === totalPages" 
                @click="changePage(currentPage + 1)">
                下一页
              </button>
            </div>
          </div>

          <!-- Task Detail Modal -->
          <div v-if="showModal" class="modal-overlay" @click="closeModal">
            <div class="modal-content" @click.stop>
              <div class="modal-header">
                <h3>{{ selectedType === 'pending' ? '任务详情' : '成绩详情' }}</h3>
                <button class="close-btn" @click="closeModal">×</button>
              </div>
              
              <div class="modal-body" v-if="selectedTask">
                <!-- Pending Task Details -->
                <template v-if="selectedType === 'pending'">
                  <div class="detail-row">
                    <span class="label">任务名称</span>
                    <span class="value">{{ selectedTask.title }}</span>
                  </div>
                  <div class="detail-row">
                    <span class="label">截止日期</span>
                    <span class="value">{{ selectedTask.deadline }}</span>
                  </div>
                  
                  <div class="exercises-list">
                    <div class="exercises-title">运动项目 (共 {{ selectedTask.exercises?.length || 0 }} 项)</div>
                    <div v-for="(ex, idx) in selectedTask.exercises" :key="idx" class="exercise-item">
                      <span class="ex-name">{{ ex.type }}</span>
                      <span class="ex-target">{{ ex.target }}{{ ex.unit }}</span>
                      <span class="ex-weight">权重 {{ (ex.weight * 100).toFixed(0) }}%</span>
                    </div>
                  </div>
                  
                  <div class="modal-actions">
                    <button class="btn-primary" @click="closeModal">去完成</button>
                  </div>
                </template>

                <!-- Completed Task Details -->
                <template v-else>
                  <div class="detail-row">
                    <span class="label">任务名称</span>
                    <span class="value">{{ selectedTask.taskTitle }}</span>
                  </div>
                  <div class="detail-row">
                    <span class="label">完成时间</span>
                    <span class="value">{{ selectedTask.completedAt }}</span>
                  </div>
                  <div class="detail-row">
                    <span class="label">总成绩</span>
                    <span class="value highlight">{{ selectedTask.totalScore }} 分</span>
                  </div>
                  
                  <div class="exercises-list">
                    <div class="exercises-title">各项运动成绩</div>
                    <div v-for="(result, idx) in selectedTask.results" :key="idx" class="exercise-item">
                      <span class="ex-name">{{ result.type }}</span>
                      <span class="ex-target">{{ result.score }} / {{ result.target }}</span>
                      <span class="ex-score">{{ Math.min(100, Math.round(result.score / result.target * 100)) }}分</span>
                    </div>
                  </div>
                </template>
              </div>
            </div>
          </div>
        </template>
        
        <!-- Home Dashboard Container (Default) -->
        <HomeDashboard v-else />
      </div>
    </main>

    <!-- Mobile Bottom Navigation -->
    <nav class="mobile-nav">
      <div 
        :class="['nav-item', { active: currentView === 'home' }]"
        @click="currentView = 'home'"
      >
        <span class="icon">🏠</span>
        <span class="label">首页</span>
      </div>
      <div 
        :class="['nav-item', { active: currentView === 'tasks' }]"
        @click="currentView = 'tasks'"
      >
        <span class="icon">📝</span>
        <span class="label">任务</span>
      </div>
      <div 
        :class="['nav-item', { active: currentView === 'voice' }]"
        @click="currentView = 'voice'"
      >
        <span class="icon">🎙️</span>
        <span class="label">语音</span>
      </div>

      <div 
        :class="['nav-item', { active: currentView === 'profile' }]"
        @click="currentView = 'profile'"
      >
        <span class="icon">👦</span>
        <span class="label">我的</span>
      </div>
    </nav>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { apiGet } from '../../api/realApi'
import { getMyDevices } from '../../api/v4Api'

import Voice from './Voice.vue'
import Profile from './Profile.vue'
import HomeDashboard from './Home.vue'

const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const pendingTasks = ref([])
const completedTasks = ref([])
const loading = ref(true)
const taskError = ref('')
const deviceError = ref('')
const currentView = ref('home')
const boundDevices = ref([])
const primaryDevice = computed(() => boundDevices.value[0] || null)
const primaryDeviceOnline = computed(() => {
  const status = primaryDevice.value?.online_status || primaryDevice.value?.status || 'offline'
  return status === 'online'
})

// Calendar & View Mode Logic
const taskViewMode = ref('calendar') // 'calendar' or 'all'
const allTasksFilter = ref('pending') // 'pending', 'completed'
const selectedDate = ref('')
const currentDateOffset = ref(0) // weeks offset from current week
const weekDays = ref([])

const formatDate = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

const generateWeekDays = () => {
  const curr = new Date()
  curr.setDate(curr.getDate() + (currentDateOffset.value * 7))
  
  // Find Monday of the week
  const day = curr.getDay()
  const diff = curr.getDate() - day + (day === 0 ? -6 : 1) // adjust when day is sunday
  const monday = new Date(curr.setDate(diff))
  
  const days = ['一', '二', '三', '四', '五', '六', '日']
  const week = []
  
  for (let i = 0; i < 7; i++) {
    const d = new Date(monday)
    d.setDate(monday.getDate() + i)
    week.push({
      name: days[i],
      number: d.getDate(),
      fullDate: formatDate(d)
    })
  }
  weekDays.value = week
}

const isToday = (dateStr) => {
  return dateStr === formatDate(new Date())
}

const currentMonthStr = computed(() => {
  if (weekDays.value.length === 0) return ''
  const firstDay = new Date(weekDays.value[0].fullDate)
  return `${firstDay.getFullYear()}年 ${firstDay.getMonth() + 1}月`
})

const changeWeek = (offset) => {
  currentDateOffset.value += offset
  generateWeekDays()
}

const resetToToday = () => {
  currentDateOffset.value = 0
  generateWeekDays()
  selectedDate.value = formatDate(new Date())
}

const hasTasksOnDate = (dateStr) => {
  return pendingTasks.value.some(t => t.deadline && typeof t.deadline === 'string' && t.deadline.startsWith(dateStr)) || 
         completedTasks.value.some(t => t.completedAt && typeof t.completedAt === 'string' && t.completedAt.startsWith(dateStr))
}

const getTaskCountOnDate = (dateStr, type) => {
  if (type === 'pending') {
    return pendingTasks.value.filter(t => t.deadline && typeof t.deadline === 'string' && t.deadline.startsWith(dateStr)).length
  } else {
    return completedTasks.value.filter(t => t.completedAt && typeof t.completedAt === 'string' && t.completedAt.startsWith(dateStr)).length
  }
}

const filteredPendingTasks = computed(() => {
  if (taskViewMode.value === 'all') {
    if (allTasksFilter.value !== 'pending') return []
    return pendingTasks.value
  }
  
  if (!selectedDate.value) return pendingTasks.value
  return pendingTasks.value.filter(t => !t.deadline || t.deadline.startsWith(selectedDate.value))
})

const filteredCompletedTasks = computed(() => {
  if (taskViewMode.value === 'all') {
    if (allTasksFilter.value !== 'completed') return []
    return completedTasks.value
  }
  
  if (!selectedDate.value) return completedTasks.value
  return completedTasks.value.filter(t => t.completedAt && t.completedAt.startsWith(selectedDate.value))
})

// Pagination logic
const currentPage = ref(1)
const pageSize = ref(7)

watch([taskViewMode, allTasksFilter, selectedDate], () => {
  currentPage.value = 1
})

const combinedTasksList = computed(() => {
  const list = []
  if (filteredPendingTasks.value.length > 0) {
    list.push(...filteredPendingTasks.value.map(t => ({ type: 'pending', id: 'p-'+t.id, data: t })))
  }
  if (filteredCompletedTasks.value.length > 0) {
    list.push(...filteredCompletedTasks.value.map(t => ({ type: 'completed', id: 'c-'+t.id, data: t })))
  }
  return list
})

const totalPages = computed(() => {
  return Math.ceil(combinedTasksList.value.length / pageSize.value)
})

const paginatedTasks = computed(() => {
  if (taskViewMode.value === 'calendar') {
    return combinedTasksList.value // Do not paginate in calendar view to show what's due today
  }
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return combinedTasksList.value.slice(start, end)
})

const changePage = (page) => {
  if (page >= 1 && page <= totalPages.value) {
    currentPage.value = page
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
}


const showModal = ref(false)
const selectedTask = ref(null)
const selectedType = ref('')
let closeTimeoutId = null

const openModal = (task, type) => {
  if (closeTimeoutId) {
    clearTimeout(closeTimeoutId)
    closeTimeoutId = null
  }
  selectedTask.value = task
  selectedType.value = type
  showModal.value = true
}

const closeModal = () => {
  showModal.value = false
  closeTimeoutId = setTimeout(() => {
    selectedTask.value = null
    selectedType.value = ''
    closeTimeoutId = null
  }, 300)
}

const normalizeTaskPayload = (payload = {}) => ({
  pending: Array.isArray(payload.pending) ? payload.pending : [],
  completed: Array.isArray(payload.completed) ? payload.completed : []
})

const fetchDashboardDevices = async () => {
  deviceError.value = ''
  try {
    const devRes = await getMyDevices()
    if (devRes.code === 200) {
      boundDevices.value = devRes.data || []
      if (boundDevices.value.length === 0) {
        currentView.value = 'profile'
      }
    }
  } catch (err) {
    deviceError.value = err.message || '设备状态获取失败'
  }
}

const fetchTasks = async () => {
  loading.value = true
  taskError.value = ''
  try {
    const res = await apiGet('/api/parent/tasks')
    if (res.code === 200) {
      const data = normalizeTaskPayload(res.data)
      pendingTasks.value = data.pending
      completedTasks.value = data.completed
    } else {
      taskError.value = res.message || '任务获取失败'
    }
  } catch (error) {
    taskError.value = error.message || '任务接口暂时不可用'
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  resetToToday() // Initialize calendar
  await Promise.all([fetchDashboardDevices(), fetchTasks()])
})
</script>

<style scoped>
.feedback-banner {
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
}

.feedback-banner.warning {
  background: #FFFBEB;
  color: #B45309;
  border-color: #FCD34D;
}

.dashboard-container {
  display: flex;
  min-height: 100vh;
  background-color: #f7f8fa;
}

/* PC 侧边栏 */
.pc-sidebar {
  width: 260px;
  background: white;
  border-right: 1px solid #eaedf0;
  display: flex;
  flex-direction: column;
  position: fixed;
  left: 0;
  top: 0;
  bottom: 0;
  z-index: 10;
  border-radius: 0 24px 24px 0;
  box-shadow: 2px 0 12px rgba(0,0,0,0.03);
}

.sidebar-header {
  padding: 24px;
}

.logo {
  font-size: 24px;
  font-weight: 800;
  color: #FF6B6B;
  display: flex;
  align-items: center;
  gap: 8px;
}

.sidebar-nav {
  flex: 1;
  padding: 0 12px;
}

.sidebar-nav .nav-item {
  display: flex;
  align-items: center;
  padding: 14px 20px;
  margin-bottom: 8px;
  border-radius: 16px;
  cursor: pointer;
  color: #57606a;
  font-weight: 500;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.sidebar-nav .nav-item:hover {
  background-color: #f6f8fa;
  color: #24292f;
}

.sidebar-nav .nav-item.active {
  background-color: #E8F8F5;
  color: #4ECDC4;
  font-weight: 700;
  transform: translateX(4px);
}

.sidebar-nav .icon {
  margin-right: 12px;
  font-size: 18px;
}

.sidebar-footer {
  padding: 16px;
  border-top: 1px solid #eaedf0;
}

.user-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.avatar {
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, #FFD93D 0%, #FF6B6B 100%);
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 16px;
  box-shadow: 0 4px 10px rgba(255,107,107,0.3);
}

.username {
  font-size: 14px;
  color: #24292f;
}

/* 主内容区 */
.main-content {
  flex: 1;
  margin-left: 260px;
  padding: 32px;
}

.content-wrapper {
  max-width: 1000px;
  margin: 0 auto;
}

.page-header {
  margin-bottom: 24px;
  display: flex;
  justify-content: flex-end;
}

.view-toggle {
  display: flex;
  background: #F1F5F9;
  padding: 4px;
  border-radius: 12px;
  gap: 4px;
}

.toggle-btn {
  border: none;
  background: transparent;
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 600;
  color: #64748B;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.toggle-btn:hover {
  color: #0F172A;
}

.toggle-btn.active {
  background: white;
  color: #3B82F6;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.records-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.list-row-item {
  background: white;
  padding: 12px 18px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border: 1px solid #eaedf0;
  cursor: pointer;
  transition: all 0.2s ease;
}

.list-row-item:hover {
  background: #f8fafc;
  border-color: #cbd5e1;
  transform: translateX(4px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.02);
}

.row-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: 1;
  min-width: 0;
}

.row-icon {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  flex-shrink: 0;
}

.pending-bg {
  background: #FEF3C7;
  color: #D97706;
}

.completed-bg {
  background: #ECFDF5;
  color: #059669;
}

.row-info {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.row-info h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: #0F172A;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: 0.3px;
}

.row-info .date {
  margin: 0;
  font-size: 13px;
  color: #64748B;
  display: flex;
  align-items: center;
  gap: 4px;
}

.tiny-icon {
  font-size: 12px;
  opacity: 0.8;
}

.row-right {
  display: flex;
  align-items: center;
  gap: 24px;
  flex-shrink: 0;
  text-align: right;
}

.row-badge {
  font-size: 13px;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 100px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.pending-badge {
  background: #FFF7ED;
  color: #C2410C;
}

.row-score {
  font-size: 13px;
  color: #64748B;
  font-weight: 500;
  background: #F8FAFC;
  padding: 4px 12px;
  border-radius: 100px;
}

.row-score span {
  font-size: 20px;
  font-weight: 800;
  color: #059669;
}

.row-action {
  font-size: 14px;
  font-weight: 600;
  color: #3B82F6;
  opacity: 0;
  transform: translateX(-8px);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  align-items: center;
  gap: 4px;
}

.row-action.completed-action {
  color: #059669;
}

.list-row-item:hover .row-action {
  opacity: 1;
  transform: translateX(0);
}

.action-arrow {
  transition: transform 0.2s;
}

.list-row-item:hover .action-arrow {
  transform: translateX(4px);
}

.all-tasks-header {
  margin-bottom: 24px;
  display: flex;
  justify-content: flex-start;
}

.filter-tabs {
  display: flex;
  gap: 8px;
  background: #F8FAFC;
  padding: 6px;
  border-radius: 14px;
  border: 1px solid #E2E8F0;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: none;
}

.filter-tabs::-webkit-scrollbar {
  display: none;
}

.filter-tab {
  background: transparent;
  border: none;
  padding: 8px 16px;
  border-radius: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #64748B;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;
}

.filter-tab:hover {
  color: #0F172A;
  background: rgba(255,255,255,0.5);
}

.filter-tab.active {
  background: white;
  color: #3B82F6;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

/* Pagination Styles */
.pagination-wrapper {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 16px;
  margin-top: 32px;
  padding: 16px 0;
}

.page-btn {
  background: white;
  border: 1px solid #E2E8F0;
  color: #0F172A;
  padding: 8px 16px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
}

.page-btn:hover:not(:disabled) {
  background: #F8FAFC;
  border-color: #CBD5E1;
}

.page-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  background: #F1F5F9;
}

.page-info {
  font-size: 14px;
  color: #64748B;
  font-weight: 500;
}

.mobile-nav {
  display: none;
}


@media (max-width: 768px) {
  .feedback-banner {
  margin-bottom: 16px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
}

.feedback-banner.warning {
  background: #FFFBEB;
  color: #B45309;
  border-color: #FCD34D;
}

.dashboard-container {
    display: block;
    padding-bottom: 80px;
  }

  .pc-sidebar {
    display: none;
  }

  .main-content {
    margin-left: 0;
    padding: 20px;
  }

  .mobile-nav {
    display: flex;
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    background: white;
    border-top: 1px solid #eaedf0;
    z-index: 100;
    padding-bottom: env(safe-area-inset-bottom);
  }

  .mobile-nav .nav-item {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 12px 0;
    color: #999;
    font-size: 11px;
  }

  .mobile-nav .nav-item.active {
    color: #1890ff;
  }

  .mobile-nav .icon {
    font-size: 22px;
    margin-bottom: 4px;
  }

  .page-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
  
  .view-toggle {
    width: 100%;
  }

  .toggle-btn {
    flex: 1;
  }

  .list-row-item {
    padding: 14px 16px;
  }
  .row-right {
    gap: 12px;
  }
  .row-action {
    display: none;
  }
}



/* Calendar Slider Styles */
.calendar-slider {
  background: white;
  border-radius: 20px;
  padding: 24px;
  margin-bottom: 24px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.02);
  border: 1px solid #eaedf0;
}

.calendar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.calendar-header h2 {
  font-size: 18px;
  font-weight: 700;
  color: #0F172A;
  margin: 0;
}

.calendar-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.icon-btn, .today-btn {
  background: #F1F5F9;
  border: none;
  color: #475569;
  border-radius: 8px;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 600;
  transition: all 0.2s;
}

.icon-btn {
  width: 32px;
  height: 32px;
}

.today-btn {
  padding: 0 12px;
  height: 32px;
  font-size: 13px;
}

.icon-btn:hover, .today-btn:hover {
  background: #E2E8F0;
  color: #0F172A;
}

.week-days {
  display: flex;
  justify-content: space-between;
}

.day-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  flex: 1;
}

.day-name {
  font-size: 13px;
  color: #64748B;
  font-weight: 500;
}

.day-number-wrapper {
  width: 44px;
  height: 44px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-radius: 14px;
  background: transparent;
  transition: all 0.2s;
  position: relative;
}

.day-number {
  font-size: 16px;
  font-weight: 700;
  color: #1E293B;
  transition: color 0.2s;
  z-index: 2;
}

.day-item:hover .day-number-wrapper {
  background: #F8FAFC;
}

.day-item.active .day-number-wrapper {
  background: #FF6B6B;
  box-shadow: 0 4px 12px rgba(255, 107, 107, 0.3);
}

.day-item.active .day-number {
  color: white;
}

.day-item.is-today .day-number {
  color: #3B82F6;
}
.day-item.active.is-today .day-number {
  color: white;
}

.task-dots {
  display: flex;
  gap: 4px;
  position: absolute;
  bottom: 4px;
  z-index: 2;
}

.dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  box-shadow: 0 1px 2px rgba(0,0,0,0.1);
}

.pending-dot {
  background: #F59E0B;
}

.day-item.active .pending-dot {
  background: #FEF3C7;
  box-shadow: none;
}

.completed-dot {
  background: #10B981;
}

.day-item.active .completed-dot {
  background: #ECFDF5;
}

.empty-text {
  background: white;
  border-radius: 16px;
  padding: 48px 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #94A3B8;
  font-size: 14px;
  text-align: center;
  border: 1px dashed #E2E8F0;
}

.empty-icon {
  font-size: 56px;
  margin-bottom: 16px;
  opacity: 0.8;
}

.daily-tasks {
  margin-top: 16px;
}

.daily-title {
  font-size: 18px;
  font-weight: 700;
  color: #0F172A;
  margin: 0 0 16px 0;
  padding-left: 4px;
}




.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 20px;
  animation: fadeIn 0.2s ease;
}

.modal-content {
  background: white;
  width: 100%;
  max-width: 420px;
  border-radius: 24px;
  padding: 32px;
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.15);
  animation: slideIn 0.4s cubic-bezier(0.34, 1.56, 0.64, 1);
  border: 4px solid rgba(255,255,255,0.5);
}

.modal-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.modal-header h3 {
  margin: 0;
  font-size: 24px;
  font-weight: 800;
  color: #2D3436;
}

.close-btn {
  background: none;
  border: none;
  font-size: 28px;
  color: #999;
  cursor: pointer;
  padding: 0;
  line-height: 1;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid #f0f0f0;
}

.detail-row:last-child {
  border-bottom: none;
  margin-bottom: 0;
}

.detail-row .label {
  color: #7f8c8d;
}

.detail-row .value {
  color: #2c3e50;
  font-weight: 500;
  text-align: right;
}

.detail-row .value.highlight {
  color: #FF6B6B;
  font-weight: 800;
  font-size: 22px;
}

.modal-actions {
  margin-top: 24px;
}

.btn-primary {
  width: 100%;
  padding: 16px;
  background: linear-gradient(135deg, #FF6B6B 0%, #FF8E53 100%);
  color: white;
  border: none;
  border-radius: 16px;
  font-size: 18px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
  box-shadow: 0 6px 16px rgba(255,107,107,0.3);
}

.btn-primary:hover {
  transform: translateY(-3px);
  box-shadow: 0 10px 24px rgba(255,107,107,0.4);
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes slideIn {
  from { transform: translateY(20px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}


.exercises-list {
  margin-top: 16px;
  padding: 12px;
  background: #fafafa;
  border-radius: 8px;
}

.exercises-title {
  font-weight: 600;
  color: #2c3e50;
  margin-bottom: 12px;
  font-size: 14px;
}

.exercise-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px dashed #e8e8e8;
}

.exercise-item:last-child {
  border-bottom: none;
}

.ex-name {
  font-weight: 500;
  color: #34495e;
}

.ex-target {
  color: #666;
}

.ex-weight {
  color: #999;
  font-size: 12px;
}

.ex-score {
  color: #4ECDC4;
  font-weight: 800;
  font-size: 16px;
}

.empty-text {
  color: #999;
  text-align: center;
  padding: 40px;
}

/* ========== 设备状态指示器 ========== */

/* 侧边栏设备卡片 (Solid Modern Accent) */
.device-status-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  margin-bottom: 16px;
  background: #F8FAFC; /* Slate 50 */
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid #E2E8F0; /* Slate 200 */
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
}

.device-status-card:hover {
  background: #EEF2FF; /* Indigo 50 - subtly draws attention */
  transform: translateY(-2px);
  box-shadow: 0 8px 16px rgba(79, 70, 229, 0.08); /* Indigo tinted shadow */
  border-color: #C7D2FE; /* Indigo 200 */
}

.device-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  position: relative;
}

.device-dot.online {
  background: #10B981; /* Emerald 500 */
}

.device-dot.online::after {
  content: '';
  position: absolute;
  top: -4px;
  left: -4px;
  right: -4px;
  bottom: -4px;
  border-radius: 50%;
  border: 2px solid #10B981;
  opacity: 0;
  animation: ripple-green 2s infinite cubic-bezier(0.4, 0, 0.2, 1);
}

.device-dot.offline {
  background: #94A3B8; /* Slate 400 */
}

@keyframes ripple-green {
  0% { transform: scale(0.8); opacity: 0.5; }
  100% { transform: scale(2); opacity: 0; }
}

.device-brief {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 2px;
}

.device-brief-name {
  font-size: 13px;
  font-weight: 600;
  color: #0F172A; /* Slate 900 */
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: -0.01em;
}

.device-brief-status {
  font-size: 11px;
  font-weight: 500;
  color: #64748B; /* Slate 500 */
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>


