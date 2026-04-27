<template>
  <view class="page">
    <tm-navbar title="学生成绩" :left-icon="true" />

    <scroll-view scroll-y class="content">
      <!-- 搜索栏 -->
      <view class="search-bar">
        <tm-input v-model="search" placeholder="搜索学生姓名..." showClear lefticon="search-line" />
      </view>

      <!-- 学生卡片网格 -->
      <view v-if="!filteredStudents.length" style="padding: 80rpx 0; text-align: center;">
        <tm-text label="暂无学生数据" :fontSize="28" color="#999" />
      </view>
      <view class="student-grid">
        <view
          v-for="stu in filteredStudents"
          :key="stu.id"
          class="student-card"
          @click="openDetail(stu)"
        >
          <view class="card-header">
            <view class="avatar" :style="{ background: avatarColor(stu.name) }">
              {{ (stu.name || '?')[0] }}
            </view>
            <view class="card-info">
              <view class="name-row">
                <text class="stu-name">{{ stu.name }}</text>
                <view v-if="stu.is_online" class="online-dot" />
              </view>
              <tm-tag v-if="stu.class_name" size="xs" bgColor="primary">{{ stu.class_name }}</tm-tag>
            </view>
          </view>
          <view class="card-stats">
            <view class="stat-item">
              <text class="stat-val">{{ stu.task_count ?? 0 }}</text>
              <text class="stat-lbl">任务</text>
            </view>
            <view class="stat-divider" />
            <view class="stat-item">
              <text class="stat-val">{{ stu.avg_score ?? '-' }}</text>
              <text class="stat-lbl">均分</text>
            </view>
          </view>
        </view>
      </view>

      <view style="height: 60rpx;" />
    </scroll-view>

    <!-- 成绩详情弹窗 -->
    <tm-modal
      :show="showDetail"
      :title="detailStudent?.name || '学生详情'"
      @close="showDetail = false"
      @update:show="showDetail = $event"
      :hideCancel="true"
      confirmText="关闭"
      @confirm="showDetail = false"
    >
      <scroll-view scroll-y style="max-height: 60vh;">
        <view v-if="!detailRecords.length" style="padding: 32rpx; text-align: center; color: #999;">
          暂无任务记录
        </view>
        <view v-for="(rec, i) in detailRecords" :key="i" class="record-item">
          <view class="record-head">
            <text class="record-title">{{ rec.title || rec.exercise_type }}</text>
            <tm-tag size="xs" :bgColor="rec.score >= 80 ? 'green' : rec.score >= 60 ? 'orange' : 'red'">
              {{ rec.score ?? '-' }}分
            </tm-tag>
          </view>
          <text class="record-date">{{ formatDate(rec.created_at || rec.deadline) }}</text>
          <!-- 练习明细 -->
          <view v-if="rec.exercises && rec.exercises.length" class="exercise-list">
            <view v-for="(ex, j) in rec.exercises" :key="j" class="exercise-row">
              <text class="ex-name">{{ ex.name }}</text>
              <view class="ex-bar-bg">
                <view class="ex-bar-fill" :style="{ width: Math.min(ex.actual / ex.target * 100, 100) + '%' }" />
              </view>
              <text class="ex-score">{{ ex.actual }}/{{ ex.target }}</text>
            </view>
          </view>
          <view v-else class="exercise-row">
            <text class="ex-name">{{ rec.exercise_type }}</text>
            <view class="ex-bar-bg">
              <view class="ex-bar-fill" :style="{ width: Math.min((rec.actual_count || 0) / (rec.target_count || 1) * 100, 100) + '%' }" />
            </view>
            <text class="ex-score">{{ rec.actual_count ?? 0 }}/{{ rec.target_count ?? 0 }}</text>
          </view>
        </view>
      </scroll-view>
    </tm-modal>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
// BE-01: 模块已弃用（v1.35），路径迁至 _deprecated/，待 PG-01~12 重写时移除
import { teacherApi } from '@/api/_deprecated/teacher'

const students = ref<any[]>([])
const search = ref('')
const showDetail = ref(false)
const detailStudent = ref<any>(null)
const detailRecords = ref<any[]>([])

const filteredStudents = computed(() => {
  if (!search.value) return students.value
  const q = search.value.toLowerCase()
  return students.value.filter((s: any) =>
    (s.name || '').toLowerCase().includes(q) ||
    (s.student_id || '').toLowerCase().includes(q)
  )
})

const COLORS = ['#4361ee', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444', '#0d9488', '#ec4899']
function avatarColor(name: string) {
  let h = 0
  for (let i = 0; i < (name || '').length; i++) h = (h + name.charCodeAt(i)) % COLORS.length
  return COLORS[h]
}

function formatDate(d: string) {
  if (!d) return ''
  return d.slice(0, 10)
}

function openDetail(stu: any) {
  detailStudent.value = stu
  detailRecords.value = stu.tasks || stu.records || []
  showDetail.value = true
}

onMounted(async () => {
  try {
    const res = await teacherApi.getStudents()
    students.value = Array.isArray(res) ? res : (res as any)?.students || []
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
})
</script>

<style scoped>
.content { height: calc(100vh - 100rpx); }

.search-bar { padding: 20rpx 24rpx 0; }

.student-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300rpx, 1fr));
  gap: 20rpx;
  padding: 20rpx 24rpx;
}
.student-card {
  background: #fff;
  border-radius: 16rpx;
  padding: 24rpx;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  cursor: pointer;
  transition: box-shadow 0.2s;
}
.student-card:active { box-shadow: 0 2px 16px rgba(67, 97, 238, 0.15); }

.card-header { display: flex; align-items: center; gap: 16rpx; margin-bottom: 20rpx; }
.avatar {
  width: 80rpx;
  height: 80rpx;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 18px;
  font-weight: 600;
  flex-shrink: 0;
}
.card-info { flex: 1; min-width: 0; }
.name-row { display: flex; align-items: center; gap: 8rpx; }
.stu-name { font-size: 15px; font-weight: 600; color: #333; }
.online-dot {
  width: 12rpx;
  height: 12rpx;
  border-radius: 50%;
  background: #10b981;
  flex-shrink: 0;
}

.card-stats {
  display: flex;
  align-items: center;
  gap: 24rpx;
  padding-top: 16rpx;
  border-top: 1px solid #f0f0f0;
}
.stat-item { display: flex; flex-direction: column; align-items: center; flex: 1; }
.stat-val { font-size: 18px; font-weight: 700; color: #333; }
.stat-lbl { font-size: 12px; color: #999; }
.stat-divider { width: 1px; height: 36rpx; background: #e5e5e5; }

.record-item {
  padding: 20rpx 0;
  border-bottom: 1px solid #f0f0f0;
}
.record-item:last-child { border-bottom: none; }
.record-head { display: flex; justify-content: space-between; align-items: center; }
.record-title { font-size: 14px; font-weight: 600; color: #333; }
.record-date { font-size: 12px; color: #999; margin-top: 4rpx; }

.exercise-list { margin-top: 12rpx; }
.exercise-row {
  display: flex;
  align-items: center;
  gap: 12rpx;
  margin-top: 10rpx;
}
.ex-name { font-size: 13px; color: #666; width: 80px; flex-shrink: 0; }
.ex-bar-bg {
  flex: 1;
  height: 12rpx;
  background: #f0f0f0;
  border-radius: 6rpx;
  overflow: hidden;
}
.ex-bar-fill {
  height: 100%;
  background: #4361ee;
  border-radius: 6rpx;
  transition: width 0.4s ease;
}
.ex-score { font-size: 12px; color: #666; width: 60px; text-align: right; flex-shrink: 0; }

@media screen and (min-width: 768px) {
  .page { max-width: 900px; margin: 0 auto; }
  .student-grid { grid-template-columns: repeat(3, 1fr); }
}
</style>
