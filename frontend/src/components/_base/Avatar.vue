<template>
  <view class="avatar" :class="[`avatar--${size}`]" :style="avatarStyle" :aria-label="alt || name">
    <image v-if="src" class="avatar__image" :src="src" :alt="alt || name" mode="aspectFill" />
    <BaseIcon v-else-if="icon" :name="icon" :size="iconSize" aria-hidden />
    <text v-else class="avatar__initials">{{ initials }}</text>
    <view v-if="status" class="avatar__status" :class="`avatar__status--${status}`" />
  </view>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import BaseIcon from './Icon.vue'

const props = withDefaults(defineProps<{
  src?: string
  name?: string
  alt?: string
  icon?: string
  size?: 'sm' | 'md' | 'lg' | 'xl'
  status?: 'online' | 'offline' | 'busy'
  color?: string
}>(), { src: '', name: '', alt: '', icon: '', size: 'md', status: undefined, color: '' })

const sizeMap: Record<'sm' | 'md' | 'lg' | 'xl', number> = { sm: 32, md: 40, lg: 56, xl: 72 }
const iconSize = computed(() => Math.round(sizeMap[props.size] * 0.52))
const initials = computed(() => {
  const source = props.name.trim()
  if (!source) return '智'
  return Array.from(source).slice(0, 2).join('').toUpperCase()
})
const avatarStyle = computed(() => (props.color ? { background: props.color } : {}))
</script>

<style scoped>
.avatar { position: relative; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; overflow: visible; border-radius: var(--radius-pill); color: #fff; background: linear-gradient(135deg, var(--brand-primary), var(--brand-accent)); font-weight: var(--font-weight-semibold); }
.avatar--sm { width: 32px; height: 32px; font-size: var(--font-size-footnote); }
.avatar--md { width: 40px; height: 40px; font-size: var(--font-size-callout); }
.avatar--lg { width: 56px; height: 56px; font-size: var(--font-size-title-3); }
.avatar--xl { width: 72px; height: 72px; font-size: var(--font-size-title-2); }
.avatar__image { width: 100%; height: 100%; border-radius: var(--radius-pill); }
.avatar__initials { line-height: 1; }
.avatar__status { position: absolute; right: 0; bottom: 0; width: 22%; height: 22%; min-width: 8px; min-height: 8px; border: 2px solid var(--bg-primary); border-radius: var(--radius-pill); background: var(--text-tertiary); }
.avatar__status--online { background: #34c759; }
.avatar__status--offline { background: var(--text-tertiary); }
.avatar__status--busy { background: #ff3b30; }
</style>
