<template>
  <view class="page">
    <tm-navbar title="管理后台" :left-icon="true" />

    <scroll-view scroll-y class="content" @refresherrefresh="onRefresh" :refresher-triggered="refreshing" refresher-enabled>
      <!-- 统计卡片 2×2 -->
      <view class="section">
        <view class="stat-grid">
          <view class="stat-card stat-card--blue">
            <BaseIcon class="stat-card__icon" name="users" :size="28" aria-hidden />
            <text class="stat-card__value">{{ dashboard.student_count }}</text>
            <text class="stat-card__label">学生总数</text>
          </view>
          <view class="stat-card stat-card--green">
            <BaseIcon class="stat-card__icon" name="check" :size="28" aria-hidden />
            <text class="stat-card__value">{{ dashboard.active_students }}</text>
            <text class="stat-card__label">活跃学生</text>
          </view>
          <view class="stat-card stat-card--orange">
            <BaseIcon class="stat-card__icon" name="teacher" :size="28" aria-hidden />
            <text class="stat-card__value">{{ dashboard.teacher_count }}</text>
            <text class="stat-card__label">在职教师</text>
          </view>
          <view class="stat-card stat-card--purple">
            <BaseIcon class="stat-card__icon" name="school" :size="28" aria-hidden />
            <text class="stat-card__value">{{ dashboard.class_count }}</text>
            <text class="stat-card__label">班级数量</text>
          </view>
        </view>
      </view>

      <!-- 7天打卡趋势柱状图 -->
      <view class="section">
        <view class="panel">
          <view class="panel__header">
            <view class="panel__title">
              <BaseIcon name="chart" :size="18" aria-hidden />
              <text>打卡趋势</text>
            </view>
            <text class="panel__subtitle">近7天打卡记录</text>
          </view>
          <view class="bar-chart" v-if="trendHasData">
            <view class="bar-chart__bars">
              <view
                v-for="(item, i) in trendData"
                :key="i"
                class="bar-col"
              >
                <text class="bar-col__value">{{ item.count }}</text>
                <view class="bar-col__track">
                  <view
                    class="bar-col__fill"
                    :style="{ height: barHeight(item.count) + '%' }"
                  />
                </view>
                <text class="bar-col__label">{{ item.label }}</text>
              </view>
            </view>
          </view>
          <view class="chart-empty" v-else>
            <BaseIcon class="chart-empty__icon" name="chart" :size="32" aria-hidden />
            <text class="chart-empty__text">暂无打卡数据</text>
          </view>
        </view>
      </view>

      <!-- 快捷操作 2×3 -->
      <view class="section">
        <view class="panel">
          <view class="panel__header">
            <view class="panel__title">
              <BaseIcon name="zap" :size="18" aria-hidden />
              <text>快捷操作</text>
            </view>
          </view>
          <view class="quick-grid">
            <view class="quick-item" @click="navigateTo('/pages/admin/teachers')">
              <BaseIcon class="quick-item__icon" name="teacher" :size="28" aria-hidden />
              <text class="quick-item__text">教师管理</text>
            </view>
            <view class="quick-item" @click="navigateTo('/pages/admin/students')">
              <BaseIcon class="quick-item__icon" name="users" :size="28" aria-hidden />
              <text class="quick-item__text">学生管理</text>
            </view>
            <view class="quick-item" @click="navigateTo('/pages/admin/classes')">
              <BaseIcon class="quick-item__icon" name="school" :size="28" aria-hidden />
              <text class="quick-item__text">班级管理</text>
            </view>
            <view class="quick-item" @click="navigateTo('/pages/admin/exercises')">
              <BaseIcon class="quick-item__icon" name="dumbbell" :size="28" aria-hidden />
              <text class="quick-item__text">运动项目</text>
            </view>
            <view class="quick-item" @click="navigateTo('/pages/admin/logs')">
              <BaseIcon class="quick-item__icon" name="clipboard" :size="28" aria-hidden />
              <text class="quick-item__text">系统日志</text>
            </view>
            <view class="quick-item" @click="navigateTo('/pages/settings/settings')">
              <BaseIcon class="quick-item__icon" name="settings" :size="28" aria-hidden />
              <text class="quick-item__text">系统设置</text>
            </view>
          </view>
        </view>
      </view>

      <view style="height: 40rpx;" />
    </scroll-view>
  </view>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { adminApi } from '@/api/modules/admin'
import BaseIcon from '@/components/_base/Icon.vue'

const refreshing = ref(false)

interface DashboardData {
  student_count: number
  active_students: number
  teacher_count: number
  class_count: number
  check_in_trend: { date: string; count: number }[]
}

const dashboard = ref<DashboardData>({
  student_count: 0,
  active_students: 0,
  teacher_count: 0,
  class_count: 0,
  check_in_trend: [],
})

// ── 趋势图数据 ──
const trendData = computed(() => {
  const raw = dashboard.value.check_in_trend || []
  return raw.map((item) => {
    const d = new Date(item.date)
    return {
      count: item.count,
      label: `${d.getMonth() + 1}/${d.getDate()}`,
    }
  })
})

const trendHasData = computed(() => trendData.value.some((d) => d.count > 0))

const trendMax = computed(() => Math.max(...trendData.value.map((d) => d.count), 1))

function barHeight(count: number): number {
  return Math.max(4, (count / trendMax.value) * 100)
}

// ── 数据加载 ──
onMounted(() => loadData())

async function loadData() {
  try {
    const res = await adminApi.getDashboard()
    if (res) {
      dashboard.value = {
        student_count: res.student_count ?? 0,
        active_students: res.active_students ?? 0,
        teacher_count: res.teacher_count ?? 0,
        class_count: res.class_count ?? 0,
        check_in_trend: res.check_in_trend ?? [],
      }
    }
  } catch (e: any) {
    uni.showToast({ title: e?.message || '加载失败', icon: 'none' })
  }
}

async function onRefresh() {
  refreshing.value = true
  await loadData()
  refreshing.value = false
}

function navigateTo(url: string) {
  uni.navigateTo({ url })
}
</script>

<style scoped>
.page {
  min-height: 100vh;
  background: #f5f5f5;
}

.content {
  height: calc(100vh - 88rpx);
}

.section {
  padding: 24rpx 24rpx 0;
}

/* ── 统计卡片 ── */
.stat-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16rpx;
}

.stat-card {
  border-radius: 16rpx;
  padding: 28rpx 24rpx 24rpx;
  position: relative;
  overflow: hidden;
  box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.06);
  color: #fff;
}

.stat-card::after {
  content: '';
  position: absolute;
  top: -30rpx;
  right: -20rpx;
  width: 100rpx;
  height: 100rpx;
  border-radius: 50%;
  opacity: 0.12;
  background: #fff;
}

.stat-card--blue {
  background: linear-gradient(135deg, #4361ee, #5c7cfa);
}

.stat-card--green {
  background: linear-gradient(135deg, #10b981, #34d399);
}

.stat-card--orange {
  background: linear-gradient(135deg, #f59e0b, #fbbf24);
}

.stat-card--purple {
  background: linear-gradient(135deg, #a55eea, #8854d0);
}

.stat-card__icon {
  display: inline-flex;
  margin-bottom: 8rpx;
}

.stat-card__value {
  font-size: 52rpx;
  font-weight: 800;
  line-height: 1.1;
  display: block;
}

.stat-card__label {
  font-size: 22rpx;
  opacity: 0.85;
  display: block;
  margin-top: 6rpx;
}

/* ── 面板 ── */
.panel {
  background: #fff;
  border-radius: 16rpx;
  padding: 28rpx 24rpx;
  box-shadow: 0 4rpx 16rpx rgba(0, 0, 0, 0.05);
}

.panel__header {
  margin-bottom: 20rpx;
}

.panel__title {
  font-size: 30rpx;
  font-weight: bold;
  color: #333;
  display: flex;
  align-items: center;
  gap: 8rpx;
}

.panel__subtitle {
  font-size: 22rpx;
  color: #999;
  margin-top: 4rpx;
  display: block;
}

/* ── 柱状图 ── */
.bar-chart {
  padding: 0 8rpx;
}

.bar-chart__bars {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  height: 280rpx;
  gap: 12rpx;
}

.bar-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  height: 100%;
}

.bar-col__value {
  font-size: 20rpx;
  color: #4361ee;
  font-weight: bold;
  margin-bottom: 8rpx;
}

.bar-col__track {
  flex: 1;
  width: 100%;
  max-width: 56rpx;
  background: #f0f0f0;
  border-radius: 8rpx 8rpx 0 0;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  overflow: hidden;
}

.bar-col__fill {
  width: 100%;
  background: linear-gradient(180deg, #4361ee, #6b83f2);
  border-radius: 8rpx 8rpx 0 0;
  min-height: 4rpx;
  transition: height 0.6s ease;
}

.bar-col__label {
  font-size: 20rpx;
  color: #999;
  margin-top: 8rpx;
  white-space: nowrap;
}

.chart-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48rpx 0;
}

.chart-empty__icon {
  margin-bottom: 16rpx;
  color: #999;
}

.chart-empty__text {
  font-size: 28rpx;
  color: #999;
}

/* ── 快捷操作 ── */
.quick-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 24rpx 16rpx;
}

.quick-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 24rpx 0;
  border-radius: 12rpx;
  background: #f8f9fa;
  transition: background 0.2s;
}

.quick-item:active {
  background: #e9ecef;
}

.quick-item__icon {
  margin-bottom: 12rpx;
  color: #4361ee;
}

.quick-item__text {
  font-size: 24rpx;
  color: #555;
  font-weight: 500;
}

/* ── 桌面端响应式 ── */
@media screen and (min-width: 768px) {
  .stat-grid {
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
  }

  .quick-grid {
    grid-template-columns: repeat(6, 1fr);
  }
}
</style>
