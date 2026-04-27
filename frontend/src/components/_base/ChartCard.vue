<template>
  <Card class="chart-card" :title="title" variant="elevated" :frosted="frosted" padding="none">
    <template v-if="$slots['header-right']" #header-right><slot name="header-right" /></template>
    <TrendChart :type="type" :data="data" :loading="loading" :height="height" />
    <template v-if="$slots.footer" #footer><slot name="footer" /></template>
  </Card>
</template>

<script setup lang="ts">
import Card from './Card.vue'
import TrendChart from '@/components/TrendChart.vue'

type ChartType = 'line' | 'bar' | 'pie'
export interface ChartPoint { label: string; value: number }

withDefaults(defineProps<{
  title?: string
  type?: ChartType
  data: ChartPoint[]
  loading?: boolean
  height?: number
  frosted?: boolean
}>(), { title: '', type: 'line', loading: false, height: 300, frosted: false })
</script>

<style scoped>
.chart-card :deep(.trend-chart) { background: transparent; border-radius: 0; }
</style>
