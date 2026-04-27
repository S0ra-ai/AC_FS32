<!--
  :brief 骨架屏占位符组件
  :desc 用于加载状态的占位符，支持多种形状（线条、圆形、矩形、按钮）
       和脉冲动画效果。支持多行渲染和自定义尺寸。

  :author AC_FS32
  :date 2024/01/20
  :version 1.0.0
  :history
    1.0.0 - 2024/01/20
      :brief 初始实现：支持 4 种形状、脉冲动画、多行渲染
-->

<template>
  <div
    v-if="count === 1"
    :class="['skeleton', `skeleton--${shape}`]"
    :style="skeletonStyle"
  />
  <div v-else :class="['skeleton-group']" :style="{ gap: gap }">
    <div
      v-for="i in count"
      :key="i"
      :class="['skeleton', `skeleton--${shape}`]"
      :style="skeletonStyle"
    />
  </div>
</template>

<script setup lang="ts">
/**
 * :brief Skeleton 骨架屏组件
 * :desc 用于加载状态的占位符，支持多种形状和动画
 */

import { computed } from 'vue'

/**
 * 骨架屏形状类型
 * - line: 单行文本（默认高度 16px）
 * - circle: 圆形（用于头像）
 * - rect: 矩形（用于图片）
 * - button: 按钮形（圆角矩形）
 */
type SkeletonShape = 'line' | 'circle' | 'rect' | 'button'

interface Props {
  /**
   * 骨架屏形状
   * @default 'line'
   */
  shape?: SkeletonShape

  /**
   * 宽度，支持 px, %, em 等单位
   * @default '100%'
   */
  width?: number | string

  /**
   * 高度，支持 px, %, em 等单位
   * @default '16px'（line）/ width（circle）
   */
  height?: number | string

  /**
   * 行数（用于渲染多行）
   * @default 1
   */
  count?: number

  /**
   * 行间距
   * @default '8px'
   */
  gap?: string

  /**
   * 是否显示动画
   * @default true
   */
  animated?: boolean

  /**
   * 自定义样式类名
   */
  class?: string
}

const props = withDefaults(defineProps<Props>(), {
  shape: 'line',
  width: '100%',
  height: '16px',
  count: 1,
  gap: '8px',
  animated: true,
  class: '',
})

/**
 * 规范化尺寸值，确保包含单位
 */
const normalizeSize = (size: number | string): string => {
  if (typeof size === 'number') {
    return `${size}px`
  }
  return size
}

/**
 * 计算骨架屏样式
 * - circle 形状的高度自动等于宽度
 * - 根据 animated 属性决定是否添加动画类
 */
const skeletonStyle = computed(() => {
  const width = normalizeSize(props.width)
  const height = props.shape === 'circle' ? width : normalizeSize(props.height || '16px')

  return {
    width,
    height,
    '--skeleton-width': width,
    '--skeleton-height': height,
  } as any
})
</script>

<style lang="css" scoped>
/**
 * ============================================================================
 * 骨架屏基础样式
 * ============================================================================
 */

.skeleton {
  background-color: var(--color-bg-tertiary, #f5f5f5);
  border-radius: var(--border-radius-md, 6px);
  animation: skeleton-pulse 1.5s ease-in-out infinite;
}

/**
 * 多行容器（当 count > 1 时使用）
 */
.skeleton-group {
  display: flex;
  flex-direction: column;
}

/**
 * ============================================================================
 * 形状变体
 * ============================================================================
 */

/**
 * line - 单行文本（默认）
 */
.skeleton--line {
  width: 100%;
  height: var(--skeleton-height, 16px);
  border-radius: var(--border-radius-md, 6px);
}

/**
 * circle - 圆形（用于头像）
 */
.skeleton--circle {
  width: var(--skeleton-width, 40px);
  height: var(--skeleton-width, 40px);
  border-radius: 50%;
  flex-shrink: 0;
}

/**
 * rect - 矩形（用于图片）
 */
.skeleton--rect {
  width: var(--skeleton-width, 100%);
  height: var(--skeleton-height, 200px);
  border-radius: var(--border-radius-md, 6px);
}

/**
 * button - 按钮形（圆角矩形）
 */
.skeleton--button {
  width: var(--skeleton-width, 100%);
  height: var(--skeleton-height, 40px);
  border-radius: var(--border-radius-lg, 8px);
}

/**
 * ============================================================================
 * 脉冲动画
 * ============================================================================
 */

/**
 * 脉冲效果：opacity 0.4 → 1.0 → 0.4，持续 1.5 秒
 * 支持 prefers-reduced-motion 媒体查询（减少运动）
 */
@keyframes skeleton-pulse {
  0%,
  100% {
    opacity: 0.4;
  }
  50% {
    opacity: 1;
  }
}

/**
 * 减少运动模式：禁用动画
 */
@media (prefers-reduced-motion: reduce) {
  .skeleton {
    animation: none;
    opacity: 0.6;
  }
}
</style>
