<template>
  <div class="adm-input-wrapper">
    <label v-if="label" :for="inputId" class="adm-input__label">
      {{ label }}
      <span v-if="required" class="adm-input__required">*</span>
    </label>
    <div class="adm-input__container">
      <input
        :id="inputId"
        v-bind="$attrs"
        :value="modelValue"
        :placeholder="placeholder"
        :type="type"
        :disabled="disabled"
        :class="[
          'adm-input__field',
          { 'adm-input__field--error': errorMessage },
          { 'adm-input__field--disabled': disabled },
        ]"
        @input="$emit('update:modelValue', ($event.target as HTMLInputElement).value)"
        @blur="$emit('blur')"
        @focus="$emit('focus')"
      />
      <span v-if="$slots.suffix" class="adm-input__suffix">
        <slot name="suffix" />
      </span>
    </div>
    <div v-if="errorMessage" class="adm-input__error">
      {{ errorMessage }}
    </div>
    <div v-if="helperText && !errorMessage" class="adm-input__helper">
      {{ helperText }}
    </div>
  </div>
</template>

<script lang="ts" setup>
/**
 * :brief 输入框组件
 * :desc 包装原生 input，支持标签、错误提示、辅助文本
 * :version 1.0.0
 */

import { computed } from 'vue';

interface Props {
  modelValue: string;
  label?: string;
  placeholder?: string;
  type?: string;
  disabled?: boolean;
  required?: boolean;
  errorMessage?: string;
  helperText?: string;
}

interface Emits {
  'update:modelValue': [value: string];
  blur: [];
  focus: [];
}

const props = withDefaults(defineProps<Props>(), {
  modelValue: '',
  label: '',
  placeholder: '',
  type: 'text',
  disabled: false,
  required: false,
  errorMessage: '',
  helperText: '',
});

defineEmits<Emits>();

const inputId = computed(() => `input-${Math.random().toString(36).substr(2, 9)}`);
</script>

<style lang="css" scoped>
.adm-input-wrapper {
  display: flex;
  flex-direction: column;
  width: 100%;
}

.adm-input__label {
  margin-bottom: var(--spacing-2);
  font-size: var(--font-size-body-sm);
  font-weight: var(--font-weight-medium);
  color: var(--color-text);
}

.adm-input__required {
  color: var(--color-danger);
}

.adm-input__container {
  position: relative;
  display: flex;
  align-items: center;
}

.adm-input__field {
  width: 100%;
  padding: var(--spacing-3) var(--spacing-4);
  font-size: var(--font-size-body-md);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  background-color: var(--color-bg);
  color: var(--color-text);
  transition: all var(--transition-base);

  &::placeholder {
    color: var(--color-text-tertiary);
  }

  &:hover:not(:disabled):not(.adm-input__field--disabled) {
    border-color: var(--color-border-dark);
  }

  &:focus:not(:disabled):not(.adm-input__field--disabled) {
    outline: none;
    border-color: var(--color-primary);
    box-shadow: 0 0 0 3px rgba(24, 144, 255, 0.1);
  }

  &:disabled,
  &.adm-input__field--disabled {
    background-color: var(--color-bg-disabled);
    color: var(--color-text-disabled);
    cursor: not-allowed;
  }

  &.adm-input__field--error {
    border-color: var(--color-danger);

    &:focus {
      box-shadow: 0 0 0 3px rgba(255, 77, 79, 0.1);
    }
  }
}

.adm-input__suffix {
  position: absolute;
  right: var(--spacing-4);
  display: flex;
  align-items: center;
  color: var(--color-text-tertiary);
  pointer-events: none;
}

.adm-input__error {
  margin-top: var(--spacing-2);
  font-size: var(--font-size-caption);
  color: var(--color-danger);
}

.adm-input__helper {
  margin-top: var(--spacing-2);
  font-size: var(--font-size-caption);
  color: var(--color-text-tertiary);
}
</style>
