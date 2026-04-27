/**
 * 设计系统快速开始示例
 * 演示如何在实际项目中使用设计系统
 */

# Ant Design Mobile 设计系统 - 快速开始

## 🏃 30 秒快速上手

### 1. 基本颜色使用

```vue
<template>
  <!-- 方式 1: CSS 变量 -->
  <div style="color: var(--color-primary);">蓝色文本</div>

  <!-- 方式 2: 工具类 -->
  <div class="text-primary">蓝色文本</div>

  <!-- 方式 3: 背景色 -->
  <div class="bg-primary text-white p-4">主色背景</div>
</template>
```

### 2. 按钮使用

```vue
<template>
  <Button>默认按钮</Button>
  <Button variant="primary">主按钮</Button>
  <Button variant="danger">删除按钮</Button>
</template>

<script setup>
import Button from '@/components/_base/Button.vue';
</script>
```

### 3. 卡片布局

```vue
<template>
  <Card title="我的卡片">
    <p>卡片内容</p>
  </Card>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
</script>
```

---

## 📚 常用颜色速查表

```typescript
// 在 TypeScript 中使用
import { colors } from '@/theme/colors';

colors.primary      // #1890ff - 蓝色
colors.success      // #52c41a - 绿色
colors.warning      // #faad14 - 橙色
colors.danger       // #ff4d4f - 红色

// 灰度梯度
colors.neutral[0]   // #ffffff - 白
colors.neutral[500] // #595959 - 中灰
colors.neutral[900] // #000000 - 黑
```

---

## 🎨 常用工具类速查表

### 布局

```html
<!-- Flex 布局 -->
<div class="flex">flex 容器</div>
<div class="flex flex-center">水平垂直居中</div>
<div class="flex flex-between">两端对齐</div>
<div class="flex flex-col gap-4">竖向排列，间距 16px</div>

<!-- Grid 布局 -->
<div class="grid-2">2 列网格</div>
<div class="grid-3">3 列网格</div>
<div class="grid-4">4 列网格</div>
```

### 间距

```html
<!-- Margin 外边距 -->
<div class="m-4">四周 16px 边距</div>
<div class="mx-4">左右 16px 边距</div>
<div class="mt-4">顶部 16px 边距</div>
<div class="mb-4">底部 16px 边距</div>

<!-- Padding 内边距 -->
<div class="p-4">四周 16px 内边距</div>
<div class="px-4">左右 16px 内边距</div>

<!-- Gap (Flex/Grid 间距) -->
<div class="flex gap-4">flex 子元素间距 16px</div>
```

### 文本

```html
<!-- 对齐 -->
<p class="text-center">居中对齐</p>
<p class="text-left">左对齐</p>
<p class="text-right">右对齐</p>

<!-- 样式 -->
<p class="text-bold">加粗</p>
<p class="text-semibold">半加粗</p>
<p class="text-truncate">单行截断...</p>
<p class="text-truncate-2">两行截断...</p>

<!-- 颜色 -->
<p class="text-primary">蓝色</p>
<p class="text-success">绿色</p>
<p class="text-danger">红色</p>
<p class="text-muted">灰色</p>
```

### 颜色

```html
<!-- 文本颜色 -->
<span class="text-primary">主色文本</span>
<span class="text-success">成功文本</span>
<span class="text-warning">警告文本</span>
<span class="text-danger">危险文本</span>

<!-- 背景颜色 -->
<div class="bg-primary text-white p-4">主色背景</div>
<div class="bg-success text-white p-4">成功背景</div>
<div class="bg-light p-4">浅灰背景</div>
```

### 边框和圆角

```html
<!-- 边框 -->
<div class="border p-4">有边框</div>
<div class="border-t">上边框</div>
<div class="border-l">左边框</div>

<!-- 圆角 -->
<div class="rounded p-4">6px 圆角</div>
<div class="rounded-lg p-4">8px 圆角</div>
<div class="rounded-full">完全圆形</div>

<!-- 组合 -->
<div class="border rounded-lg p-4 shadow-md">带边框的卡片</div>
```

### 阴影

```html
<div class="shadow-sm p-4">小阴影</div>
<div class="shadow-md p-4">中阴影</div>
<div class="shadow-lg p-4">大阴影</div>
<div class="shadow-xl p-4">超大阴影</div>
```

### 显示/隐藏

```html
<!-- 基础 -->
<div class="hidden">隐藏</div>
<div class="block">显示为 block</div>
<div class="inline">显示为 inline</div>

<!-- 响应式 -->
<div class="hidden-mobile">仅桌面显示</div>
<div class="hidden-tablet">仅移动端显示</div>
<div class="hidden-desktop">仅移动端显示</div>
```

---

## 🔧 常用 CSS 变量

```css
/* 颜色 */
--color-primary: #1890ff;
--color-success: #52c41a;
--color-danger: #ff4d4f;
--color-text: #262626;
--color-bg: #ffffff;

/* 排版 */
--font-size-h1: 32px;
--font-size-body-md: 14px;
--font-weight-semibold: 600;

/* 间距 */
--spacing-1: 4px;
--spacing-4: 16px;
--spacing-8: 32px;

/* 圆角 */
--radius-lg: 6px;
--radius-xl: 8px;

/* 阴影 */
--shadow-md: 0 2px 8px rgba(0, 0, 0, 0.06);
--shadow-lg: 0 4px 16px rgba(0, 0, 0, 0.08);

/* 断点 */
--bp-xs: 0px;      /* 手机 */
--bp-sm: 576px;    /* 平板 */
--bp-md: 768px;    /* 小桌面 */
--bp-lg: 992px;    /* 桌面 */
--bp-xl: 1200px;   /* 大桌面 */
```

---

## 📱 响应式断点

```
XS:   0px        (手机竖屏)
SM: 576px        (手机横屏/平板竖屏)
MD: 768px        (平板横屏/小桌面)
LG: 992px        (桌面)
XL: 1200px       (大桌面)
XXL: 1400px      (超大屏)
```

---

## 🎯 常见使用场景

### 场景 1: 创建一个简单卡片列表

```vue
<template>
  <div class="p-4">
    <h1 class="text-h1 mb-4">我的列表</h1>
    
    <div class="grid-2 gap-4">
      <Card v-for="item in items" :key="item.id">
        <h3 class="text-h5 mb-2">{{ item.title }}</h3>
        <p class="text-body-sm text-muted">{{ item.desc }}</p>
      </Card>
    </div>
  </div>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
import { ref } from 'vue';

const items = ref([
  { id: 1, title: '项目 1', desc: '描述' },
  { id: 2, title: '项目 2', desc: '描述' },
  { id: 3, title: '项目 3', desc: '描述' },
  { id: 4, title: '项目 4', desc: '描述' },
]);
</script>
```

### 场景 2: 创建表单

```vue
<template>
  <Card title="登录">
    <form class="flex flex-col gap-4" @submit="handleSubmit">
      <Input
        v-model="username"
        label="用户名"
        placeholder="输入用户名"
        required
      />
      <Input
        v-model="password"
        type="password"
        label="密码"
        placeholder="输入密码"
        required
      />
      <Button variant="primary">登录</Button>
    </form>
  </Card>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
import Input from '@/components/_base/Input.vue';
import Button from '@/components/_base/Button.vue';
import { ref } from 'vue';

const username = ref('');
const password = ref('');

const handleSubmit = (e) => {
  e.preventDefault();
  console.log('提交:', { username: username.value, password: password.value });
};
</script>
```

### 场景 3: 响应式布局

```vue
<template>
  <div class="flex gap-4">
    <!-- 侧边栏：仅桌面显示 -->
    <aside class="hidden-tablet" style="width: 200px;">
      <Card title="导航">
        <nav class="flex flex-col gap-2">
          <a href="#">菜单 1</a>
          <a href="#">菜单 2</a>
        </nav>
      </Card>
    </aside>

    <!-- 主内容 -->
    <main class="flex-1">
      <Card title="内容">
        <p>这是主内容区域</p>
      </Card>
    </main>
  </div>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
</script>
```

### 场景 4: 深色模式支持

```vue
<template>
  <div class="p-4">
    <h1 class="text-h1">我支持深色模式</h1>
    <div class="bg-light p-4 rounded mt-4">
      背景色会自动适应深色模式
    </div>
  </div>
</template>

<script setup>
// 无需额外代码，CSS 变量会自动适应
</script>

<style scoped>
/* 这会在深色模式下自动变色 */
.my-element {
  color: var(--color-text);
  background: var(--color-bg);
}
</style>
```

---

## 🐛 常见问题

### Q: 样式没有生效？

**A:** 检查以下几点：
1. 确保在 `App.vue` 中导入了全局样式
2. 清除浏览器缓存
3. 重启开发服务器

### Q: 响应式不工作？

**A:**
1. 确保使用了正确的工具类 (.hidden-mobile, .grid-2, 等)
2. 使用浏览器 F12 切换设备模式测试
3. 检查媒体查询断点值是否正确

### Q: 为什么颜色在深色模式下看不清？

**A:**
1. 使用 CSS 变量代替硬编码颜色
2. 检查颜色对比度（WCAG AA 标准）
3. 避免使用 `!important` 覆盖变量

### Q: 如何自定义主色？

**A:**
```typescript
// 方式 1: 修改 src/theme/colors.ts
export const colors = {
  primary: '#ff0000', // 改为你的颜色
};

// 方式 2: 运行时修改
designTokens.setCSSVariable('color-primary', '#ff0000');
```

---

## 📖 更多信息

- **完整文档**: 查看 `src/theme/DESIGN_SYSTEM.md`
- **集成指南**: 查看 `frontend/INTEGRATION_GUIDE.md`
- **检查清单**: 查看 `frontend/CHECKLIST.md`
- **官方文档**: [Ant Design Mobile](https://mobile.ant.design/zh)

---

**版本**: 1.0.0 | **更新**: 2024/01/15
