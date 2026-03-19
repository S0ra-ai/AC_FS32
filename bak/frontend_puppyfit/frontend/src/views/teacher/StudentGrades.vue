<template>
  <div class="grades-page">
    <header class="page-header">
      <div>
        <h1 class="page-title">学生成绩管理</h1>
        <p class="page-subtitle">查看并管理班级学生的运动数据（按任务维度）</p>
      </div>
    </header>

    <section class="module-card">
      <div class="card-header">
        <div class="card-icon setup-icon">
          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z" /></svg>
        </div>
        <div class="card-title-group">
          <h2 class="card-title">班级学生档案</h2>
          <p class="card-desc">学生近期的数据汇总及详情入口</p>
        </div>
      </div>
      
      <div class="card-body">
        <div v-if="loading" class="state-container">
          <svg class="spinner lg text-indigo" fill="none" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path></svg>
          <p>正在拉取学生成绩数据...</p>
        </div>
        
        <div v-else-if="loadError" class="alert alert-warning">
          <svg class="alert-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>
          <span>{{ loadError }}</span>
        </div>
        
        <div v-else class="data-container">
          <!-- Filter Toolbar -->
          <div class="filter-toolbar">
            <div class="search-box">
              <svg class="search-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z" clip-rule="evenodd" /></svg>
              <input v-model="searchKey" placeholder="搜索学生姓名..." class="search-input" />
            </div>
            <select v-model="filterClass" class="filter-select">
              <option value="">全部班级</option>
              <option v-for="cls in classOptions" :key="cls" :value="cls">{{ cls }}</option>
            </select>
            
            <select v-model="filterStatus" class="filter-select">
              <option value="">全部状态</option>
              <option value="online">已绑定及活跃</option>
              <option value="offline">暂无数据</option>
            </select>
          </div>
          
          <div v-if="filteredStudents.length === 0" class="empty-state-list">
             暂无符合条件的学生
          </div>
          
          <div v-else class="student-grid">
            <div v-for="student in filteredStudents" :key="student.id" class="student-card" @click="openDetail(student)">
            <div class="card-left">
              <div class="avatar">{{ student.name?.[0] || '学' }}</div>
              <div class="student-info">
                <div class="name-row">
                  <h3 class="name">{{ student.name }}</h3>
                  <span v-if="student.className" class="class-tag">{{ student.className }}</span>
                </div>
                <div class="status-wrap">
                  <span class="dot" :class="student.lastActive ? 'online' : 'offline'"></span>
                  <span class="active-text">{{ student.lastActive ? '活跃: ' + student.lastActive : '离线' }}</span>
                </div>
              </div>
            </div>
            <div class="card-right">
              <div class="metric-item">
                <span class="m-label">任务数</span>
                <span class="m-val">{{ student.taskRecords?.length || 0 }}</span>
              </div>
              <div class="metric-item highlight">
                <span class="m-label">平均分</span>
                <span class="m-val text-indigo">{{ student.avgScore || '-' }}</span>
              </div>
            </div>
          </div>
        </div>
        </div>
      </div>
    </section>

    <!-- Side Drawer instead of Centered Modal -->
    <div class="drawer-overlay" :class="{ 'is-open': showModal }" @click="closeModal">
      <div class="drawer-content" @click.stop :class="{ 'is-open': showModal }">
        
        <div class="drawer-header" v-if="selectedStudent">
          <div class="drawer-title-group">
            <div class="avatar-small">{{ selectedStudent.name?.[0] || '学' }}</div>
            <div>
              <h3>{{ selectedStudent.name }} - 成绩明细</h3>
              <p>共参与了 {{ selectedStudent.taskRecords?.length || 0 }} 项体能任务</p>
            </div>
          </div>
          <button class="icon-btn close-btn" @click="closeModal" title="关闭详情">
            <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <div class="drawer-body" v-if="selectedStudent">
          <div v-if="!selectedStudent.taskRecords || selectedStudent.taskRecords.length === 0" class="state-container empty">
            <div class="empty-icon">
              <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
            </div>
            <p>该学生暂无已完成的任务记录</p>
          </div>

          <div class="timeline" v-else>
            <div v-for="record in selectedStudent.taskRecords" :key="record.id" class="timeline-item task-record-card">
              <div class="task-record-header">
                <div class="task-info">
                  <h4 class="task-title">{{ record.taskTitle }}</h4>
                  <span class="task-date"><svg class="inline-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" /></svg>{{ record.completedAt }}</span>
                </div>
                <div class="task-score-badge">
                  <span class="score-num">{{ record.totalScore }}</span>
                  <span class="score-unit">分</span>
                </div>
              </div>

              <div class="exercise-list">
                <div v-for="(result, idx) in record.results" :key="idx" class="exercise-row">
                  <div class="ex-info-col">
                    <span class="ex-name">{{ result.type }}</span>
                    <!-- Miniature progress bar -->
                    <div class="progress-bar-bg" v-if="(result.target || 0) > 0">
                      <div class="progress-bar-fill" :style="{ width: Math.min(100, Math.round(result.score / result.target * 100)) + '%' }"></div>
                    </div>
                  </div>
                  
                  <div class="ex-action-col">
                    <!-- Inline Edit Mode -->
                    <div v-if="editingKey === `${record.id}-${result.type}`" class="inline-edit-box">
                      <input type="number" v-model.number="tempScore" class="modern-input score-input-sm" />
                      <input type="text" v-model="tempReason" class="modern-input reason-input-sm" placeholder="修改原因(必填)" />
                      <div class="edit-actions">
                        <button class="action-btn success-btn" @click="saveScore(record, result)" :disabled="!tempReason.trim()" title="确认修改">
                          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>
                        </button>
                        <button class="action-btn cancel-btn" @click="cancelEdit" title="取消">
                          <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
                        </button>
                      </div>
                    </div>

                    <!-- View Mode -->
                    <div v-else class="view-box">
                      <div class="score-text">
                        <span class="ex-data">{{ result.score }} <span class="divider">/</span> {{ result.target }}</span>
                        <span class="ex-percent">{{ (result.target || 0) > 0 ? Math.min(100, Math.round(result.score / result.target * 100)) : 0 }}%</span>
                      </div>
                      <button class="icon-btn edit-trigger-btn" @click.stop="startEdit(record, result)" title="修正分数">
                        <svg fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z" /></svg>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { apiGet } from '../../api/realApi'
import { updateTeacherScore } from '../../api/v4Api'

const students = ref([])
const searchKey = ref('')
const filterStatus = ref('')
const filterClass = ref('')

const classOptions = computed(() => {
  const names = students.value.map(s => s.className).filter(Boolean)
  return [...new Set(names)]
})

const filteredStudents = computed(() => {
  return students.value.filter(s => {
    const matchSearch = !searchKey.value || (s.name && s.name.includes(searchKey.value))
    const matchClass = !filterClass.value || s.className === filterClass.value
    
    let matchStatus = true;
    if (filterStatus.value === 'online') {
      matchStatus = !!s.lastActive;
    } else if (filterStatus.value === 'offline') {
      matchStatus = !s.lastActive;
    }
    
    return matchSearch && matchClass && matchStatus
  })
})

const loading = ref(true)
const loadError = ref('')
const showModal = ref(false)
const selectedStudent = ref(null)
const editingKey = ref(null)
const tempScore = ref(0)
const tempReason = ref('')

const fetchStudents = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const res = await apiGet('/api/teacher/students')
    if (res.code === 200) {
      students.value = res.data || []
    } else {
      loadError.value = res.message || '学生列表加载失败'
    }
  } catch (err) {
    loadError.value = err.message || '学生列表加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(fetchStudents)

const openDetail = (student) => {
  selectedStudent.value = student
  showModal.value = true
}

const closeModal = () => {
  showModal.value = false
  cancelEdit()
}

const startEdit = (record, result) => {
  editingKey.value = `${record.id}-${result.type}`
  tempScore.value = result.score
}

const cancelEdit = () => {
  editingKey.value = null
  tempScore.value = 0
  tempReason.value = ''
}

const recomputeAverage = (student) => {
  if (!student?.taskRecords?.length) return
  student.avgScore = Math.round(
    student.taskRecords.reduce((acc, item) => acc + (item.totalScore || 0), 0) / student.taskRecords.length
  )
}

const saveScore = async (record, result) => {
  if (!tempReason.value.trim()) {
    alert('请填写修改原因')
    return
  }

  try {
    const res = await updateTeacherScore({
      recordId: record.id,
      exerciseType: result.type,
      newScore: tempScore.value,
      reason: tempReason.value.trim()
    })

    if (res.code === 200) {
      result.score = tempScore.value
      if (typeof res.data?.totalScore === 'number') {
        record.totalScore = res.data.totalScore
      }
      recomputeAverage(selectedStudent.value)
      cancelEdit()
      alert('修改成功！')
    } else {
      alert(res.message || '修改失败')
    }
  } catch (err) {
    alert(err.message || '修改失败')
  }
}
</script>

<style scoped>
.grades-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* Header & Alerts */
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

.state-container {
  padding: 48px 24px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  color: #64748B;
  text-align: center;
  background: white;
  border-radius: 16px;
  border: 1px dashed #E2E8F0;
}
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

.alert {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 500;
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


/* Module Card from Dashboard Standard */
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
.card-icon svg { width: 20px; height: 20px; }
.setup-icon {
  background: linear-gradient(135deg, #6366F1 0%, #4F46E5 100%);
  box-shadow: 0 4px 10px -2px rgba(99, 102, 241, 0.3);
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


/* Filter Toolbar */
.filter-toolbar {
  display: flex;
  gap: 16px;
  align-items: center;
  margin-bottom: 24px;
}
.search-box {
  position: relative;
  flex: 1;
  max-width: 320px;
}
.search-icon {
  position: absolute;
  left: 14px;
  top: 50%;
  transform: translateY(-50%);
  width: 18px;
  height: 18px;
  color: #94A3B8;
  pointer-events: none;
}
.search-input {
  width: 100%;
  padding: 10px 16px 10px 40px;
  border: 1px solid #E2E8F0;
  border-radius: 12px;
  font-size: 14px;
  color: #0F172A;
  background: white;
  transition: all 0.2s;
  outline: none;
}
.search-input:focus {
  border-color: #6366F1;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
}
.search-input::placeholder {
  color: #94A3B8;
}
.filter-select {
  padding: 10px 16px;
  border: 1px solid #E2E8F0;
  border-radius: 12px;
  font-size: 14px;
  color: #0F172A;
  background: white;
  outline: none;
  cursor: pointer;
  transition: all 0.2s;
  min-width: 140px;
}
.filter-select:focus {
  border-color: #6366F1;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
}
.empty-state-list {
  text-align: center;
  color: #94A3B8;
  padding: 40px;
  font-size: 14px;
  background: #F8FAFC;
  border-radius: 12px;
  margin-top: 10px;
}

/* Student Grid */
.student-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 20px;
}
.student-card {
  background: #FFFFFF;
  border-radius: 16px;
  padding: 20px;
  border: 1px solid #E2E8F0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 1px 3px rgba(0,0,0,0.02);
}
.student-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.05), 0 4px 6px -4px rgba(0, 0, 0, 0.05);
  border-color: #CBD5E1;
}

.card-left {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}
.avatar {
  width: 44px;
  height: 44px;
  background: linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%);
  color: #4F46E5;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 18px;
  flex-shrink: 0;
  box-shadow: 0 2px 4px rgba(79, 70, 229, 0.1) inset;
}
.student-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.student-info .name {
  margin: 0;
  color: #0F172A;
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.name-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.class-tag {
  display: inline-block;
  padding: 2px 8px;
  background: #EEF2FF;
  color: #4F46E5;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
}
.status-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}
.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}
.dot.online { background: #10B981; }
.dot.offline { background: #94A3B8; }
.active-text {
  color: #64748B;
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-right {
  display: flex;
  gap: 16px;
  text-align: right;
  flex-shrink: 0;
}
.metric-item {
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  gap: 2px;
}
.m-label {
  font-size: 11px;
  color: #64748B;
  font-weight: 500;
  text-transform: uppercase;
  letter-spacing: 0.02em;
}
.m-val {
  font-size: 16px;
  font-weight: 700;
  color: #334155;
  line-height: 1.2;
}
.m-val.text-indigo {
  color: #4F46E5;
  font-size: 20px;
}

/* Side Drawer Component */
.drawer-overlay {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.4);
  backdrop-filter: blur(2px);
  z-index: 1000;
  opacity: 0;
  visibility: hidden;
  transition: all 0.3s ease;
}
.drawer-overlay.is-open {
  opacity: 1;
  visibility: visible;
}

.drawer-content {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 100%;
  max-width: 500px;
  background: #F8FAFC;
  box-shadow: -10px 0 25px -5px rgba(0, 0, 0, 0.1), -4px 0 10px -5px rgba(0, 0, 0, 0.05);
  transform: translateX(100%);
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1);
  display: flex;
  flex-direction: column;
}
.drawer-content.is-open {
  transform: translateX(0);
}

.drawer-header {
  padding: 24px;
  background: #FFFFFF;
  border-bottom: 1px solid #E2E8F0;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-shrink: 0;
}
.drawer-title-group {
  display: flex;
  align-items: center;
  gap: 16px;
}
.avatar-small {
  width: 48px;
  height: 48px;
  background: #F1F5F9;
  color: #0F172A;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 20px;
}
.drawer-title-group h3 {
  margin: 0 0 4px;
  color: #0F172A;
  font-size: 20px;
  font-weight: 700;
}
.drawer-title-group p {
  margin: 0;
  color: #64748B;
  font-size: 13px;
}

.icon-btn {
  background: none;
  border: none;
  cursor: pointer;
  padding: 8px;
  border-radius: 8px;
  color: #94A3B8;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}
.icon-btn:hover {
  background: #F1F5F9;
  color: #0F172A;
}
.icon-btn svg { width: 20px; height: 20px; }

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
}

/* Empty State */
.state-container.empty {
  background: transparent;
  border: none;
  margin-top: 40px;
}
.empty-icon {
  width: 64px;
  height: 64px;
  background: #F1F5F9;
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #94A3B8;
}
.empty-icon svg { width: 32px; height: 32px; }

/* Timeline & Task Cards */
.timeline {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.task-record-card {
  background: #FFFFFF;
  border-radius: 16px;
  border: 1px solid #E2E8F0;
  box-shadow: 0 1px 2px rgba(0,0,0,0.02);
  overflow: hidden;
}
.task-record-header {
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #FFFFFF;
  border-bottom: 1px solid #F1F5F9;
}
.task-info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.task-title {
  margin: 0;
  color: #0F172A;
  font-size: 15px;
  font-weight: 600;
}
.task-date {
  color: #64748B;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.inline-icon { width: 14px; height: 14px; }
.task-score-badge {
  display: flex;
  align-items: baseline;
  gap: 2px;
  background: #EEF2FF;
  padding: 6px 14px;
  border-radius: 10px;
  color: #4338CA;
}
.score-num { font-size: 20px; font-weight: 700; line-height: 1; }
.score-unit { font-size: 12px; font-weight: 600; }

.exercise-list {
  padding: 4px 20px;
}
.exercise-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 0;
  border-bottom: 1px solid #F8FAFC;
}
.exercise-row:last-child {
  border-bottom: none;
}
.ex-info-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 100px;
}
.ex-name {
  color: #334155;
  font-size: 14px;
  font-weight: 600;
}
.progress-bar-bg {
  width: 100%;
  height: 6px;
  background: #F1F5F9;
  border-radius: 999px;
  overflow: hidden;
}
.progress-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #6366F1, #818CF8);
  border-radius: 999px;
  transition: width 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.ex-action-col {
  display: flex;
  justify-content: flex-end;
}

/* View Mode */
.view-box {
  display: flex;
  align-items: center;
  gap: 16px;
}
.score-text {
  display: flex;
  align-items: baseline;
  gap: 10px;
}
.ex-data {
  color: #0F172A;
  font-size: 15px;
  font-weight: 600;
  font-feature-settings: "tnum";
}
.ex-data .divider {
  color: #94A3B8;
  font-weight: 400;
  margin: 0 2px;
}
.ex-percent {
  color: #10B981;
  font-size: 13px;
  font-weight: 600;
  background: #ECFDF5;
  padding: 2px 6px;
  border-radius: 6px;
}

/* Edit Mode */
.inline-edit-box {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #F8FAFC;
  padding: 8px;
  border-radius: 10px;
  border: 1px solid #E2E8F0;
}
.modern-input {
  border: 1px solid #CBD5E1;
  border-radius: 6px;
  padding: 6px 10px;
  font-size: 13px;
  color: #0F172A;
  background: #FFFFFF;
  outline: none;
  transition: all 0.2s;
  box-shadow: 0 1px 2px rgba(0,0,0,0.02) inset;
}
.modern-input:focus {
  border-color: #6366F1;
  box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.1);
}
.score-input-sm { width: 60px; font-weight: 600;}
.reason-input-sm { width: 140px; }
.edit-actions {
  display: flex;
  gap: 4px;
}
.action-btn {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.2s;
}
.action-btn svg { width: 16px; height: 16px; }
.success-btn {
  background: #10B981;
  color: white;
}
.success-btn:hover:not(:disabled) { background: #059669; }
.success-btn:disabled {
  background: #E2E8F0;
  color: #94A3B8;
  cursor: not-allowed;
}
.cancel-btn {
  background: #F1F5F9;
  color: #64748B;
}
.cancel-btn:hover {
  background: #E2E8F0;
  color: #0F172A;
}

@media (max-width: 640px) {
  .drawer-content { width: 100%; max-width: 100%; }
  .inline-edit-box { flex-wrap: wrap; }
  .reason-input-sm { width: 100%; }
}
</style>
