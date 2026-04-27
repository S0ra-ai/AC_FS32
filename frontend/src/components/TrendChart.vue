<template>
  <view class="trend-chart">
    <view v-if="loading" class="chart-loading">
      <skeleton :loading="true" variant="card" :lines="5" />
    </view>
    <view v-else-if="!hasData" class="chart-empty">
      <BaseIcon class="chart-empty__icon" name="chart" :size="32" :stroke-width="1.8" aria-hidden />
      <text class="chart-empty__text">暂无数据</text>
    </view>
    <canvas
      v-else
      :id="`chart-${chartId}`"
      class="chart-canvas"
      style="width: 100%; height: 300rpx;"
    />
  </view>
</template>

<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import BaseIcon from '@/components/_base/Icon.vue'

export interface TrendChartProps {
  type?: 'line' | 'bar' | 'pie'
  title?: string
  data: Array<{ label: string; value: number }>
  loading?: boolean
  height?: number
}

const props = withDefaults(defineProps<TrendChartProps>(), {
  type: 'line',
  height: 300,
  loading: false,
})

const chartId = ref(`chart-${Date.now()}-${Math.random()}`)
const hasData = computed(() => props.data && props.data.length > 0)

let echarts: any = null

onMounted(async () => {
  // 异步加载 ECharts
  try {
    const module = await import('echarts')
    echarts = module.default
  } catch (e) {
    console.warn('[TrendChart] ECharts 加载失败', e)
    // 降级处理: 使用 Canvas 手绘
    drawFallbackChart()
  }
})

watch(
  () => props.data,
  () => {
    if (echarts) {
      renderChart()
    }
  },
  { deep: true },
)

function renderChart() {
  // 由于 uni-app Canvas API 限制，这里使用简化的 SVG 绘制方案
  // 完整的 ECharts 集成可以使用 uniapp-echarts 适配器
  drawFallbackChart()
}

function drawFallbackChart() {
  const canvas = uni.createCanvasContext(chartId.value) as any
  if (!canvas) return

  const width = 375
  const height = 300
  const padding = 40
  const data = props.data

  if (data.length === 0) return

  const maxValue = Math.max(...data.map(d => d.value))
  const minValue = 0

  // 绘制背景
  canvas.fillStyle = '#fff'
  canvas.fillRect(0, 0, width, height)

  // 绘制坐标轴
  canvas.strokeStyle = '#ddd'
  canvas.lineWidth = 1
  canvas.beginPath()
  canvas.moveTo(padding, padding)
  canvas.lineTo(padding, height - padding)
  canvas.lineTo(width - padding, height - padding)
  canvas.stroke()

  // 绘制折线
  canvas.strokeStyle = '#4361ee'
  canvas.lineWidth = 2
  canvas.beginPath()

  data.forEach((item, i) => {
    const x = padding + (i / (data.length - 1)) * (width - padding * 2)
    const y = height - padding - ((item.value - minValue) / (maxValue - minValue)) * (height - padding * 2)

    if (i === 0) {
      canvas.moveTo(x, y)
    } else {
      canvas.lineTo(x, y)
    }
  })

  canvas.stroke()

  // 绘制数据点
  canvas.fillStyle = '#4361ee'
  data.forEach((item, i) => {
    const x = padding + (i / (data.length - 1)) * (width - padding * 2)
    const y = height - padding - ((item.value - minValue) / (maxValue - minValue)) * (height - padding * 2)

    canvas.beginPath()
    canvas.arc(x, y, 4, 0, 2 * Math.PI)
    canvas.fill()
  })

  canvas.draw()
}
</script>

<style scoped>
.trend-chart {
  padding: 20rpx;
  background: #fff;
  border-radius: 12rpx;
}

.chart-canvas {
  display: block;
  width: 100%;
}

.chart-loading,
.chart-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 300rpx;
}

.chart-empty {
  flex-direction: column;
  color: #999;
}

.chart-empty__icon {
  font-size: 64rpx;
  margin-bottom: 16rpx;
}

.chart-empty__text {
  font-size: 26rpx;
  color: #999;
}
</style>
