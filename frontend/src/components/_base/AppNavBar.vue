<template>
  <view class="app-nav" :class="{ 'app-nav--large': largeTitle, 'app-nav--frosted': frosted, 'app-nav--bordered': bordered }">
    <view class="app-nav__bar">
      <button v-if="showBack" class="app-nav__button" type="button" :aria-label="backLabel" @click="emit('back')">
        <BaseIcon name="chevron" :size="22" aria-hidden class="app-nav__back-icon" />
        <text v-if="backText" class="app-nav__button-text">{{ backText }}</text>
      </button>
      <view v-else class="app-nav__side"><slot name="left" /></view>

      <view class="app-nav__center">
        <text v-if="!largeTitle" class="app-nav__title">{{ title }}</text>
        <text v-if="subtitle && !largeTitle" class="app-nav__subtitle">{{ subtitle }}</text>
      </view>

      <view class="app-nav__side app-nav__side--right"><slot name="right" /></view>
    </view>

    <view v-if="largeTitle" class="app-nav__large-title-wrap">
      <text class="app-nav__large-title">{{ title }}</text>
      <text v-if="subtitle" class="app-nav__large-subtitle">{{ subtitle }}</text>
    </view>
  </view>
</template>

<script setup lang="ts">
import BaseIcon from './Icon.vue'

withDefaults(defineProps<{
  title: string
  subtitle?: string
  largeTitle?: boolean
  showBack?: boolean
  backText?: string
  backLabel?: string
  frosted?: boolean
  bordered?: boolean
}>(), {
  subtitle: '',
  largeTitle: true,
  showBack: false,
  backText: '',
  backLabel: '返回',
  frosted: true,
  bordered: true,
})

const emit = defineEmits<{ back: [] }>()
</script>

<style scoped>
.app-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  padding-top: env(safe-area-inset-top);
  color: var(--text-primary);
  background: var(--bg-primary);
}
.app-nav--frosted {
  background: var(--material-chrome);
  backdrop-filter: var(--backdrop-filter);
  -webkit-backdrop-filter: var(--backdrop-filter);
}
.app-nav--bordered { border-bottom: 1px solid var(--separator); }
.app-nav__bar {
  display: flex;
  align-items: center;
  min-height: 44px;
  padding: 0 var(--spacing-16);
}
.app-nav__side {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  min-width: 72px;
}
.app-nav__side--right { justify-content: flex-end; }
.app-nav__center {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 0;
}
.app-nav__title {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: var(--font-size-headline);
  line-height: var(--line-height-headline);
  font-weight: var(--font-weight-headline);
}
.app-nav__subtitle,
.app-nav__large-subtitle {
  color: var(--text-secondary);
  font-size: var(--font-size-footnote);
  line-height: var(--line-height-footnote);
}
.app-nav__button {
  display: inline-flex;
  align-items: center;
  gap: var(--spacing-4);
  min-height: 44px;
  padding: 0;
  border: 0;
  color: var(--brand-primary);
  background: transparent;
}
.app-nav__button::after { border: 0; }
.app-nav__back-icon { transform: rotate(180deg); }
.app-nav__button-text { font-size: var(--font-size-body); line-height: var(--line-height-body); }
.app-nav__large-title-wrap {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-4);
  padding: var(--spacing-8) var(--spacing-16) var(--spacing-16);
}
.app-nav__large-title {
  font-size: var(--font-size-large-title);
  line-height: var(--line-height-large-title);
  font-weight: var(--font-weight-large-title);
  letter-spacing: var(--letter-spacing-large-title);
}
</style>
