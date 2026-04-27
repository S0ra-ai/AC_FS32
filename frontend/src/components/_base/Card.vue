<template>
  <view
    class="ios-card"
    :class="[
      `ios-card--${variant}`,
      `ios-card--padding-${padding}`,
      `ios-card--shadow-${shadowLevel}`,
      { 'ios-card--frosted': frosted, 'ios-card--interactive': interactive },
    ]"
    @click="handleClick"
  >
    <view v-if="title || $slots['header-right']" class="ios-card__header">
      <text v-if="title" class="ios-card__title">{{ title }}</text>
      <slot name="header-right" />
    </view>
    <view class="ios-card__body">
      <slot />
    </view>
    <view v-if="$slots.footer" class="ios-card__footer">
      <slot name="footer" />
    </view>
  </view>
</template>

<script setup lang="ts">
interface Props {
  title?: string
  variant?: 'plain' | 'grouped' | 'elevated'
  padding?: 'none' | 'sm' | 'md' | 'lg'
  shadowLevel?: 'none' | 'sm' | 'md' | 'lg'
  frosted?: boolean
  interactive?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  title: '',
  variant: 'grouped',
  padding: 'md',
  shadowLevel: 'sm',
  frosted: false,
  interactive: false,
})

const emit = defineEmits<{
  click: []
}>()

function handleClick(): void {
  if (props.interactive) emit('click')
}
</script>

<style scoped>
.ios-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  color: var(--text-primary);
  background: var(--bg-tertiary);
  border: 1px solid var(--separator);
  border-radius: var(--radius-xl);
  transition: transform var(--duration-fast) var(--easing-ios),
    box-shadow var(--duration-fast) var(--easing-ios),
    background var(--duration-fast) var(--easing-ios);
}

.ios-card--plain {
  border-color: transparent;
  background: var(--bg-primary);
}

.ios-card--grouped {
  background: var(--bg-tertiary);
}

.ios-card--elevated {
  border-color: transparent;
  background: var(--material-thick);
}

.ios-card--frosted {
  background: var(--material-regular);
  backdrop-filter: var(--backdrop-filter);
  -webkit-backdrop-filter: var(--backdrop-filter);
}

.ios-card--interactive:active {
  transform: scale(0.985);
  background: var(--fill-primary);
}

.ios-card--shadow-none { box-shadow: none; }
.ios-card--shadow-sm { box-shadow: var(--shadow-sm); }
.ios-card--shadow-md { box-shadow: var(--shadow-md); }
.ios-card--shadow-lg { box-shadow: var(--shadow-lg); }

.ios-card__header,
.ios-card__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-12);
  padding: var(--spacing-16);
}

.ios-card__header {
  border-bottom: 1px solid var(--separator);
}

.ios-card__footer {
  border-top: 1px solid var(--separator);
  background: var(--bg-secondary);
}

.ios-card__title {
  font-family: var(--font-system);
  font-size: var(--font-size-headline);
  line-height: var(--line-height-headline);
  font-weight: var(--font-weight-headline);
  letter-spacing: var(--letter-spacing-headline);
}

.ios-card__body { display: flex; flex-direction: column; }
.ios-card--padding-none .ios-card__body { padding: 0; }
.ios-card--padding-sm .ios-card__body { padding: var(--spacing-12); }
.ios-card--padding-md .ios-card__body { padding: var(--spacing-16); }
.ios-card--padding-lg .ios-card__body { padding: var(--spacing-24); }
</style>
