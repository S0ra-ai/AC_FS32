<template>
  <div class="adm-responsive-layout" :class="`layout--${layout}`">
    <!-- 侧边栏（仅桌面） -->
    <aside v-if="layout === 'sidebar' && !isMobile" class="layout__sidebar">
      <slot name="sidebar" />
    </aside>

    <!-- 主内容区 -->
    <main class="layout__content">
      <!-- 顶部栏 -->
      <header v-if="showHeader" class="layout__header">
        <slot name="header" />
      </header>

      <!-- 内容区域 -->
      <div class="layout__main">
        <slot />
      </div>

      <!-- 底部栏 -->
      <footer v-if="showFooter" class="layout__footer">
        <slot name="footer" />
      </footer>
    </main>

    <!-- 移动端底部导航 -->
    <nav v-if="layout === 'tabbar' && isMobile" class="layout__tabbar">
      <slot name="tabbar" />
    </nav>
  </div>
</template>

<script lang="ts" setup>
/**
 * :brief 响应式布局容器
 * :desc 根据屏幕大小自动调整布局（桌面侧边栏 vs 移动底部标签栏）
 * :version 1.0.0
 */

import { ref, onMounted, onUnmounted } from 'vue';

interface Props {
  layout?: 'sidebar' | 'tabbar' | 'simple';
  showHeader?: boolean;
  showFooter?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  layout: 'simple',
  showHeader: true,
  showFooter: false,
});

const isMobile = ref(false);

const checkMobile = () => {
  isMobile.value = window.innerWidth < 768;
};

onMounted(() => {
  checkMobile();
  window.addEventListener('resize', checkMobile);
});

onUnmounted(() => {
  window.removeEventListener('resize', checkMobile);
});
</script>

<style lang="css" scoped>
.adm-responsive-layout {
  display: flex;
  flex-direction: column;
  width: 100%;
  min-height: 100vh;
  background-color: var(--color-bg);
}

.layout--sidebar {
  display: flex;
  flex-direction: row;
}

.layout--tabbar {
  display: flex;
  flex-direction: column;
}

/* ============ 侧边栏布局 ============ */
.layout__sidebar {
  width: 256px;
  background-color: var(--color-bg-secondary);
  border-right: 1px solid var(--color-border-light);
  overflow-y: auto;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
}

.layout__content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
}

/* ============ 顶部栏 ============ */
.layout__header {
  flex-shrink: 0;
  background-color: var(--color-bg);
  border-bottom: 1px solid var(--color-border-light);
  padding: var(--spacing-4);
  box-shadow: var(--shadow-sm);
  position: sticky;
  top: 0;
  z-index: var(--z-sticky);
}

/* ============ 主内容区 ============ */
.layout__main {
  flex: 1;
  overflow-y: auto;
  padding: var(--spacing-4);
}

/* ============ 底部栏 ============ */
.layout__footer {
  flex-shrink: 0;
  background-color: var(--color-bg-secondary);
  border-top: 1px solid var(--color-border-light);
  padding: var(--spacing-4);
}

/* ============ 移动端底部导航 ============ */
.layout__tabbar {
  flex-shrink: 0;
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background-color: var(--color-bg);
  border-top: 1px solid var(--color-border-light);
  z-index: var(--z-sticky);
}

/* ============ 响应式 ============ */
@media (max-width: 767px) {
  .layout__sidebar {
    display: none;
  }

  .layout__header {
    padding: var(--spacing-3);
  }

  .layout__main {
    padding: var(--spacing-3);
  }

  .layout__footer {
    padding: var(--spacing-3);
  }
}

@media (min-width: 768px) {
  .layout__tabbar {
    display: none;
  }
}
</style>
