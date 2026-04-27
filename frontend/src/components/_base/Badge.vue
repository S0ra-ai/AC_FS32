<template>
  <view class="badge" :class="[`badge--${tone}`, `badge--${size}`, { 'badge--dot': dot }]">
    <text v-if="!dot" class="badge__content">{{ content }}</text>
  </view>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ content?: string | number; tone?: 'default' | 'primary' | 'success' | 'warning' | 'danger'; size?: 'sm' | 'md'; dot?: boolean }>(), { content: '', tone: 'default', size: 'md', dot: false })
</script>

<style scoped>
.badge { display: inline-flex; align-items: center; justify-content: center; min-width: 20px; height: 20px; padding: 0 var(--spacing-8); border-radius: var(--radius-pill); color: var(--text-primary); background: var(--fill-primary); box-sizing: border-box; }
.badge--sm { min-width: 16px; height: 16px; padding: 0 var(--spacing-4); }
.badge--dot { width: 8px; min-width: 8px; height: 8px; padding: 0; }
.badge--primary { color: #fff; background: var(--brand-primary); }
.badge--success { color: #fff; background: #34c759; }
.badge--warning { color: #000; background: #ffcc00; }
.badge--danger { color: #fff; background: #ff3b30; }
.badge__content { font-size: var(--font-size-caption-2); line-height: var(--line-height-caption-2); font-weight: var(--font-weight-semibold); }
.badge--md .badge__content { font-size: var(--font-size-caption-1); line-height: var(--line-height-caption-1); }
</style>
