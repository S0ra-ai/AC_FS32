<template>
  <button
    :class="[
      'adm-button',
      `adm-button--${variant}`,
      `adm-button--${size}`,
      { 'adm-button--loading': loading },
      { 'adm-button--disabled': disabled },
    ]"
    :disabled="disabled || loading"
    @click="$emit('click', $event)"
  >
    <span v-if="loading" class="adm-button__loading">
      <!-- Loading spinner can be added here -->
    </span>
    <slot>{{ label }}</slot>
  </button>
</template>

<script lang="ts" setup>
/**
 * :brief 标准化按钮组件
 * :desc 包装 Ant Design Mobile Button，提供统一的样式和交互
 * :version 1.0.0
 */

interface Props {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'lg' | 'md' | 'sm';
  label?: string;
  disabled?: boolean;
  loading?: boolean;
  htmlType?: 'button' | 'submit' | 'reset';
}

interface Emits {
  click: [event: MouseEvent];
}

const props = withDefaults(defineProps<Props>(), {
  variant: 'primary',
  size: 'md',
  label: '',
  disabled: false,
  loading: false,
  htmlType: 'button',
});

defineEmits<Emits>();
</script>

<style lang="css" scoped>
.adm-button {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-family-base);
  font-weight: var(--font-weight-medium);
  border: none;
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: all var(--transition-base);
  text-decoration: none;
  white-space: nowrap;
  user-select: none;

  &:disabled,
  &.adm-button--disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  &:active:not(:disabled):not(.adm-button--disabled) {
    transform: scale(0.98);
  }
}

/* ============ 尺寸 ============ */
.adm-button--lg {
  padding: var(--spacing-4) var(--spacing-6);
  font-size: var(--font-size-body-lg);
  min-height: 48px;
  min-width: 120px;
}

.adm-button--md {
  padding: var(--spacing-3) var(--spacing-4);
  font-size: var(--font-size-body-md);
  min-height: 40px;
  min-width: 96px;
}

.adm-button--sm {
  padding: var(--spacing-2) var(--spacing-3);
  font-size: var(--font-size-body-sm);
  min-height: 32px;
  min-width: 72px;
}

/* ============ 变体 ============ */
.adm-button--primary {
  background-color: var(--color-primary);
  color: var(--color-neutral-0);
  border: 1px solid var(--color-primary);

  &:hover:not(:disabled):not(.adm-button--disabled) {
    background-color: var(--color-primary-dark);
    border-color: var(--color-primary-dark);
  }

  &:focus:not(:disabled):not(.adm-button--disabled) {
    box-shadow: 0 0 0 3px rgba(24, 144, 255, 0.1);
  }
}

.adm-button--secondary {
  background-color: var(--color-neutral-100);
  color: var(--color-text);
  border: 1px solid var(--color-border);

  &:hover:not(:disabled):not(.adm-button--disabled) {
    background-color: var(--color-neutral-200);
  }
}

.adm-button--ghost {
  background-color: transparent;
  color: var(--color-primary);
  border: 1px solid var(--color-primary);

  &:hover:not(:disabled):not(.adm-button--disabled) {
    background-color: rgba(24, 144, 255, 0.1);
  }
}

.adm-button--danger {
  background-color: var(--color-danger);
  color: var(--color-neutral-0);
  border: 1px solid var(--color-danger);

  &:hover:not(:disabled):not(.adm-button--disabled) {
    background-color: var(--color-danger-dark);
    border-color: var(--color-danger-dark);
  }
}

/* ============ 加载状态 ============ */
.adm-button--loading {
  pointer-events: none;

  .adm-button__loading {
    display: inline-block;
    width: 1em;
    height: 1em;
    margin-right: var(--spacing-2);
    border: 2px solid currentColor;
    border-radius: 50%;
    border-top-color: transparent;
    animation: spin 0.6s linear infinite;
  }
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
