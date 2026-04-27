<template>
  <view class="page">
    <tm-navbar title="教师工作台" :left-icon="true" />

    <scroll-view scroll-y class="content">
      <!-- KPI 卡片 2x2 -->
      <view class="kpi-grid">
        <view class="kpi-card kpi-indigo">
          <BaseIcon class="kpi-emoji" name="chart" :size="24" aria-hidden />
          <text class="kpi-value">{{ stats.avg_score ?? '85.4' }}</text>
          <text class="kpi-label">班级平均分</text>
        </view>
        <view class="kpi-card kpi-teal">
          <BaseIcon class="kpi-emoji" name="trending-up" :size="24" aria-hidden />
          <text class="kpi-value">{{ stats.pass_rate ?? '78%' }}</text>
          <text class="kpi-label">本周达标率</text>
        </view>
        <view class="kpi-card kpi-amber">
          <BaseIcon class="kpi-emoji" name="alert" :size="24" aria-hidden />
          <text class="kpi-value">{{ stats.pending_tasks ?? 0 }}</text>
          <text class="kpi-label">未完成任务</text>
        </view>
        <view class="kpi-card kpi-purple">
          <BaseIcon class="kpi-emoji" name="file" :size="24" aria-hidden />
          <text class="kpi-value">{{ stats.total_tasks ?? 0 }}</text>
          <text class="kpi-label">已布置任务</text>
        </view>
      </view>

      <!-- 能力分析 -->
      <view class="section-header">
        <tm-text label="能力分析" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[32, 32, 32, 32]" :shadow="2">
        <view v-for="cap in capabilities" :key="cap.name" class="cap-row">
          <text class="cap-name">{{ cap.name }}</text>
          <view class="cap-bar-bg">
            <view class="cap-bar-fill" :style="{ width: cap.value + '%', background: cap.color }" />
          </view>
          <text class="cap-val">{{ cap.value }}%</text>
        </view>
      </tm-sheet>

      <!-- 快捷操作 -->
      <view class="section-header">
        <tm-text label="快捷操作" :fontSize="28" color="#999" />
      </view>
      <view class="action-grid">
        <view class="action-card" @click="nav('/pages/teacher/tasks')">
          <BaseIcon class="action-emoji" name="file" :size="28" aria-hidden />
          <text class="action-label">发布任务</text>
        </view>
        <view class="action-card" @click="nav('/pages/teacher/grades')">
          <BaseIcon class="action-emoji" name="clipboard" :size="28" aria-hidden />
          <text class="action-label">学生成绩</text>
        </view>
        <view class="action-card" @click="nav('/pages/teacher/profile')">
          <BaseIcon class="action-emoji" name="user" :size="28" aria-hidden />
          <text class="action-label">个人资料</text>
        </view>
      </view>

      <!-- 待办提醒 -->
      <view class="section-header">
        <tm-text label="待办提醒" :fontSize="28" color="#999" />
      </view>
      <tm-sheet :round="16" :margin="[24, 0, 24, 0]" :padding="[0, 0, 0, 0]" :shadow="2">
        <tm-cell v-for="(alert, i) in alerts" :key="i" :title="alert.text" :link="false" :showBottomBorder="i < alerts.length - 1">
          <template #avatar>
            <BaseIcon class="alert-icon" :name="alert.icon" :size="18" aria-hidden />
          </template>
          <template #right>
            <tm-tag size="xs" :bgColor="alert.color">{{ alert.badge }}</tm-tag>
          </template>
        </tm-cell>
      </tm-sheet>

      <view style="height: 60rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
// BE-01: 模块已弃用（v1.35），路径迁至 _deprecated/，待 PG-01~12 重写时移除
import { teacherApi } from '@/api/_deprecated/teacher'
import BaseIcon from '@/components/_base/Icon.vue'

const stats = reactive<Record<string, any>>({})

const capabilities = ref([
  { name: '心肺耐力', value: 72, color: '#4361ee' },
  { name: '上肢力量', value: 65, color: '#10b981' },
  { name: '核心力量', value: 80, color: '#f59e0b' },
  { name: '柔韧性', value: 58, color: '#8b5cf6' },
  { name: '爆发力', value: 70, color: '#ef4444' },
])

const alerts = [
  { icon: 'clipboard', text: '3份成绩待审批', badge: '待处理', color: 'orange' },
  { icon: 'alert', text: '2名学生活跃度预警', badge: '预警', color: 'red' },
  { icon: 'calendar', text: '期中考核提醒', badge: '即将', color: 'primary' },
]

function nav(url: string) {
  uni.navigateTo({ url })
}

onMounted(async () => {
  try {
    const res = await teacherApi.getStats()
    Object.assign(stats, res)
    if (res.capabilities) {
      capabilities.value = capabilities.value.map((c, i) => ({
        ...c,
        value: res.capabilities[i]?.value ?? c.value,
      }))
    }
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
})
</script>

<style scoped>
.content { height: calc(100vh - 100rpx); }
.section-header { padding: 24rpx 32rpx 12rpx; }

.kpi-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20rpx;
  padding: 24rpx 24rpx 0;
}
.kpi-card {
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8rpx;
  color: #fff;
}
.kpi-indigo { background: linear-gradient(135deg, #4361ee, #6c63ff); }
.kpi-teal   { background: linear-gradient(135deg, #0d9488, #10b981); }
.kpi-amber  { background: linear-gradient(135deg, #f59e0b, #fb923c); }
.kpi-purple { background: linear-gradient(135deg, #8b5cf6, #a78bfa); }
.kpi-emoji  { display: inline-flex; }
.kpi-value  { font-size: 36px; font-weight: 700; }
.kpi-label  { font-size: 13px; opacity: 0.9; }

.cap-row {
  display: flex;
  align-items: center;
  gap: 16rpx;
  margin-bottom: 20rpx;
}
.cap-row:last-child { margin-bottom: 0; }
.cap-name { font-size: 14px; color: #333; width: 80px; flex-shrink: 0; }
.cap-bar-bg {
  flex: 1;
  height: 14rpx;
  background: #f0f0f0;
  border-radius: 7rpx;
  overflow: hidden;
}
.cap-bar-fill {
  height: 100%;
  border-radius: 7rpx;
  transition: width 0.6s ease;
}
.cap-val { font-size: 13px; color: #666; width: 44px; text-align: right; flex-shrink: 0; }

.action-grid {
  display: flex;
  gap: 20rpx;
  padding: 0 24rpx;
}
.action-card {
  flex: 1;
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12rpx;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  cursor: pointer;
}
.action-card:active { opacity: 0.7; }
.action-emoji { display: inline-flex; color: #4361ee; }
.alert-icon { margin-right: 8px; color: #4361ee; }
.action-label { font-size: 14px; color: #333; }

@media screen and (min-width: 768px) {
  .page { max-width: 800px; margin: 0 auto; }
}
</style>
