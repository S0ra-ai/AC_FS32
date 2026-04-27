<template>
  <div class="adm-card" :class="[`adm-card--shadow-${shadowLevel}`]">
    <div v-if="title" class="adm-card__header">
      <h3 class="adm-card__title">{{ title }}</h3>
      <slot name="header-right" />
    </div>
    <div class="adm-card__body">
      <slot />
    </div>
    <div v-if="$slots.footer" class="adm-card__footer">
      <slot name="footer" />
    </div>
  </div>
</template>

<script lang="ts" setup>
/**
 * :brief 卡片容器组件
 * :desc 提供统一的卡片样式和阴影级别控制
 * :version 1.0.0
 */

interface Props {
  title?: string;
  shadowLevel?: 'sm' | 'md' | 'lg';
}

withDefaults(defineProps<Props>(), {
  title: '',
  shadowLevel: 'md',
});
</script>

<style lang="css" scoped>
.adm-card {
  background-color: var(--color-bg);
  border-radius: var(--radius-xl);
  border: 1px solid var(--color-border-light);
  overflow: hidden;
  transition: box-shadow var(--transition-base);
}

.adm-card--shadow-sm {
  box-shadow: var(--shadow-sm);
}

.adm-card--shadow-md {
  box-shadow: var(--shadow-md);
}

.adm-card--shadow-lg {
  box-shadow: var(--shadow-lg);
}

.adm-card__header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: var(--spacing-4);
  border-bottom: 1px solid var(--color-border-light);
}

.adm-card__title {
  margin: 0;
  font-size: var(--font-size-h5);
  font-weight: var(--font-weight-semibold);
  color: var(--color-text);
}

.adm-card__body {
  padding: var(--spacing-4);
}

.adm-card__footer {
  padding: var(--spacing-4);
  border-top: 1px solid var(--color-border-light);
  background-color: var(--color-bg-secondary);
}
</style>
