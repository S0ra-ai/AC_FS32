<!--
  :brief 兼容层骨架屏组件
  :desc 面向历史 easycom 用法，内部复用 DS-04 _base/Skeleton。
-->

<template>
  <BaseSkeleton
    v-if="loading !== false"
    :variant="resolvedVariant"
    :lines="resolvedLines"
    :height="normalizedHeight"
    :animated="animated"
  />
  <slot v-else />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import BaseSkeleton from '@/components/_base/Skeleton.vue'

type LegacyShape = 'line' | 'circle' | 'rect' | 'button'
type SkeletonVariant = 'text' | 'card' | 'avatar' | 'list' | 'dashboard'

const props = withDefaults(defineProps<{
  loading?: boolean
  variant?: SkeletonVariant | 'detail'
  shape?: LegacyShape
  lines?: number
  count?: number
  width?: number | string
  height?: number | string
  animated?: boolean
}>(), {
  loading: true,
  variant: undefined,
  shape: 'line',
  lines: undefined,
  count: 1,
  width: '100%',
  height: '',
  animated: true,
})

const resolvedVariant = computed<SkeletonVariant>(() => {
  if (props.variant === 'detail') return 'card'
  if (props.variant) return props.variant
  if (props.shape === 'circle') return 'avatar'
  if (props.shape === 'rect' || props.shape === 'button') return 'card'
  return 'text'
})

const resolvedLines = computed(() => props.lines || props.count || (resolvedVariant.value === 'list' ? 5 : 3))
const normalizedHeight = computed(() => {
  const height = props.height
  if (!height) return ''
  return typeof height === 'number' ? `${height}px` : height
})
</script>
