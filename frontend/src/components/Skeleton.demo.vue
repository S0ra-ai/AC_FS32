<!--
  Skeleton 组件演示文件
  展示所有支持的形状、配置和用法
-->

<template>
  <div class="demo-container">
    <h2>Skeleton 骨架屏组件演示</h2>

    <!-- ====== 单行骨架 ====== -->
    <section class="demo-section">
      <h3>单行文本骨架</h3>
      <div class="demo-card">
        <Skeleton shape="line" width="100%" height="16px" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="line" width="100%" height="16px" /&gt;
      </div>
    </section>

    <!-- ====== 多行段落骨架 ====== -->
    <section class="demo-section">
      <h3>多行段落骨架（3 行）</h3>
      <div class="demo-card">
        <Skeleton shape="line" :count="3" gap="8px" width="100%" height="14px" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="line" count="3" gap="8px" width="100%" height="14px" /&gt;
      </div>
    </section>

    <!-- ====== 圆形头像骨架 ====== -->
    <section class="demo-section">
      <h3>圆形头像骨架</h3>
      <div class="demo-card">
        <Skeleton shape="circle" width="48px" height="48px" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="circle" width="48px" height="48px" /&gt;
      </div>
    </section>

    <!-- ====== 矩形图片骨架 ====== -->
    <section class="demo-section">
      <h3>矩形图片骨架</h3>
      <div class="demo-card">
        <Skeleton shape="rect" width="100%" height="200px" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="rect" width="100%" height="200px" /&gt;
      </div>
    </section>

    <!-- ====== 按钮骨架 ====== -->
    <section class="demo-section">
      <h3>按钮形骨架</h3>
      <div class="demo-card">
        <Skeleton shape="button" width="120px" height="40px" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="button" width="120px" height="40px" /&gt;
      </div>
    </section>

    <!-- ====== 禁用动画 ====== -->
    <section class="demo-section">
      <h3>禁用动画的骨架</h3>
      <div class="demo-card">
        <Skeleton shape="line" width="100%" height="16px" :animated="false" />
      </div>
      <div class="demo-code">
        &lt;Skeleton shape="line" width="100%" height="16px" :animated="false" /&gt;
      </div>
    </section>

    <!-- ====== 复合示例：卡片 ====== -->
    <section class="demo-section">
      <h3>复合示例：卡片加载态</h3>
      <div class="demo-card card-example">
        <div style="display: flex; gap: 12px">
          <Skeleton shape="circle" width="64px" height="64px" />
          <div style="flex: 1">
            <Skeleton shape="line" width="80%" height="16px" />
            <Skeleton shape="line" :count="2" gap="6px" width="100%" height="12px" style="margin-top: 8px" />
          </div>
        </div>
      </div>
      <div class="demo-code">
        &lt;div style="display: flex; gap: 12px"&gt;<br/>
        &nbsp;&nbsp;&lt;Skeleton shape="circle" width="64px" height="64px" /&gt;<br/>
        &nbsp;&nbsp;&lt;div style="flex: 1"&gt;<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;&lt;Skeleton shape="line" width="80%" height="16px" /&gt;<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;&lt;Skeleton shape="line" count="2" gap="6px" width="100%" height="12px" /&gt;<br/>
        &nbsp;&nbsp;&lt;/div&gt;<br/>
        &lt;/div&gt;
      </div>
    </section>

    <!-- ====== 复合示例：列表 ====== -->
    <section class="demo-section">
      <h3>复合示例：列表加载态</h3>
      <div class="demo-card list-example">
        <div v-for="i in 3" :key="i" style="display: flex; gap: 12px; padding: 12px 0">
          <Skeleton shape="rect" width="80px" height="80px" />
          <div style="flex: 1">
            <Skeleton shape="line" width="60%" height="16px" />
            <Skeleton shape="line" :count="2" gap="6px" width="100%" height="12px" style="margin-top: 6px" />
            <Skeleton shape="button" width="100px" height="32px" style="margin-top: 8px" />
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import Skeleton from './Skeleton.vue'
</script>

<style lang="css" scoped>
.demo-container {
  padding: 20px;
  max-width: 800px;
  margin: 0 auto;
  font-family: var(--font-family-base, sans-serif);
}

.demo-section {
  margin-bottom: 32px;
}

.demo-section h3 {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 12px;
  color: var(--color-text-primary, #262626);
}

.demo-card {
  background: var(--color-bg-primary, #ffffff);
  border: 1px solid var(--color-border, #d9d9d9);
  border-radius: var(--border-radius-lg, 8px);
  padding: 20px;
  margin-bottom: 12px;
}

.demo-code {
  background: var(--color-bg-secondary, #fafafa);
  border: 1px solid var(--color-border, #d9d9d9);
  border-radius: var(--border-radius-md, 6px);
  padding: 12px;
  font-family: var(--font-family-mono, monospace);
  font-size: 12px;
  color: var(--color-text-secondary, #434343);
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-all;
}

.card-example {
  display: flex;
  align-items: center;
}

.list-example {
  border-top: 1px solid var(--color-border, #d9d9d9);
}

.list-example > div {
  border-bottom: 1px solid var(--color-border, #d9d9d9);
}

.list-example > div:last-child {
  border-bottom: none;
}
</style>
