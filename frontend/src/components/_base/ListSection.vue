<template>
  <view class="list-section">
    <text v-if="title" class="list-section__title">{{ title }}</text>
    <view class="list-section__body"><slot /></view>
    <text v-if="footer" class="list-section__footer">{{ footer }}</text>
  </view>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ title?: string; footer?: string }>(), { title: '', footer: '' })
</script>

<style scoped>
.list-section { display: flex; flex-direction: column; gap: var(--spacing-8); margin: var(--spacing-20) 0; }
.list-section__title,
.list-section__footer { padding: 0 var(--spacing-16); color: var(--text-secondary); font-size: var(--font-size-footnote); line-height: var(--line-height-footnote); }
.list-section__title { text-transform: uppercase; letter-spacing: 0.04em; }
.list-section__body { overflow: hidden; border: 1px solid var(--separator); border-radius: var(--radius-xl); background: var(--bg-tertiary); }
</style>
