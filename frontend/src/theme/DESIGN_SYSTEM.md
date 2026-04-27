/**
 * 设计系统 - 完整使用指南
 *
 * @author AC_FS32
 * @date 2024/01/15
 * @version 1.0.0
 */

# Ant Design Mobile 设计系统

## 概述

这是一个完整的、生产级别的设计系统基础，基于 **Ant Design Mobile** (ADM) 构建，为 AC_FS32 项目提供一致的视觉体验和开发效率。

## 特性

✅ **完整的颜色系统** - 主色、功能色、中性色梯度
✅ **排版规则** - 标题、正文、代码的标准化定义
✅ **响应式设计** - 移动优先的 6 个断点
✅ **CSS 变量** - 支持动态主题切换
✅ **基础组件库** - Button、Card、Input 等可复用组件
✅ **工具类 CSS** - 快速布局和样式的原子级类
✅ **暗黑模式** - 自动支持系统深色模式
✅ **高可访问性** - 满足 WCAG 标准

## 文件结构

```
src/
├── theme/                       # 设计系统核心
│   ├── colors.ts               # 颜色定义 (TS)
│   ├── typography.ts           # 排版规则 (TS)
│   ├── spacing.ts              # 间距系统 (TS)
│   ├── variables.css           # CSS 变量
│   └── overrides.ts            # ADM 定制
├── styles/                      # 全局样式
│   ├── global.css              # 基础 HTML 重置
│   ├── utilities.css           # 工具类 (flex, spacing, text 等)
│   └── responsive.css          # 响应式规则
├── components/
│   ├── _base/                  # 基础组件
│   │   ├── Button.vue          # 按钮 (primary/secondary/ghost/danger)
│   │   ├── Card.vue            # 卡片
│   │   └── Input.vue           # 输入框
│   └── _layout/                # 布局组件
│       └── ResponsiveLayout.vue # 响应式容器
└── utils/
    └── design-tokens.ts        # Token 管理工具
```

## 颜色系统

### 主色调

```typescript
import { colors } from '@/theme/colors';

colors.primary    // #1890ff - Ant Blue (主操作)
colors.success    // #52c41a - Ant Green (成功)
colors.warning    // #faad14 - Ant Orange (警告)
colors.danger     // #ff4d4f - Ant Red (危险/错误)
```

### 中性色（灰度梯度）

```typescript
// 0-900: 白到黑的 11 级灰度
colors.neutral[0]   // #ffffff - 纯白
colors.neutral[50]  // #fafafa - 背景色
colors.neutral[100] // #f5f5f5 - 次背景
colors.neutral[300] // #bfbf8f - 边框色
colors.neutral[500] // #595959 - 次文本
colors.neutral[700] // #262626 - 主文本
colors.neutral[900] // #000000 - 纯黑
```

### 文本/背景/边框快捷调色板

```typescript
import { textColors, bgColors, borderColors } from '@/theme/colors';

textColors.primary     // 主文本
textColors.secondary   // 次文本
bgColors.primary       // 主背景
bgColors.secondary     // 次背景
borderColors.default   // 默认边框
borderColors.focus     // 聚焦时边框
```

## 排版规则

### 字体族

```css
--font-family-base: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto...
--font-family-mono: Menlo, Monaco, Courier New...
```

### 字体大小级别

```typescript
import { typography } from '@/theme/typography';

// 标题
typography.title.h1 // { size: '32px', weight: 600, lineHeight: 1.35 }
typography.title.h2 // { size: '28px', weight: 600, lineHeight: 1.4 }
typography.title.h3 // { size: '24px', weight: 600, lineHeight: 1.45 }

// 正文
typography.body.lg  // { size: '16px', weight: 400, lineHeight: 1.5 }
typography.body.md  // { size: '14px', weight: 400, lineHeight: 1.57 }
typography.body.sm  // { size: '12px', weight: 400, lineHeight: 1.67 }

// 代码
typography.code     // { family: 'Menlo...', size: '12px' }
```

### 使用示例

在 Vue 组件中使用排版样式：

```vue
<template>
  <h1 class="text-h1">大标题</h1>
  <p class="text-body-md">正文内容</p>
  <span class="text-caption">辅助文本</span>
</template>

<style scoped>
.text-h1 {
  font-size: var(--font-size-h1);
  font-weight: var(--font-weight-semibold);
  line-height: var(--line-height-tight);
}
</style>
```

## 间距系统（4px 基础网格）

```typescript
import { spacing, spacingScale } from '@/theme/spacing';

spacing.xs   // 4px  - 细微间距
spacing.sm   // 8px  - 小
spacing.md   // 12px - 中小
spacing.lg   // 16px - 中（常用）
spacing.xl   // 20px - 中大
spacing['2xl'] // 24px - 大
spacing['3xl'] // 32px - 更大
spacing['4xl'] // 40px - 很大

// 数值缩放 (0-24)
spacingScale[0]  // 0
spacingScale[4]  // 16px
spacingScale[6]  // 24px
```

### 快速使用工具类

```html
<!-- Margin -->
<div class="m-4">16px 四周边距</div>
<div class="mx-4">左右 16px 边距</div>
<div class="mt-4">顶部 16px</div>

<!-- Padding -->
<div class="p-4">16px 内边距</div>
<div class="px-4">左右 16px 内边距</div>

<!-- Gap (flex/grid) -->
<div class="flex gap-4">
  <div>Item 1</div>
  <div>Item 2</div>
</div>
```

## 响应式设计

### 断点定义

```
xs: 0px     (mobile)
sm: 576px   (tablet landscape)
md: 768px   (tablet portrait / 小桌面)
lg: 992px   (desktop)
xl: 1200px  (large desktop)
xxl: 1400px (extra large)
```

### CSS 媒体查询

```css
/* 小于 576px */
@media (max-width: 575px) {
  .container { padding: 0 var(--spacing-3); }
}

/* 576px 及以上 */
@media (min-width: 576px) {
  .grid-2 { grid-template-columns: repeat(2, 1fr); }
}

/* 768px 及以上 */
@media (min-width: 768px) {
  .hidden-tablet { display: block; }
}
```

### 响应式工具类

```html
<!-- 仅在移动端隐藏 -->
<div class="hidden-mobile">仅桌面显示</div>

<!-- 仅在平板隐藏 -->
<div class="hidden-tablet">移动端和桌面显示</div>

<!-- 仅在桌面隐藏 -->
<div class="hidden-desktop">移动端和平板显示</div>

<!-- 响应式网格 -->
<div class="grid-2"><!-- 576px 以上显示 2 列 --></div>
<div class="grid-3"><!-- 992px 以上显示 3 列 --></div>
<div class="grid-4"><!-- 1200px 以上显示 4 列 --></div>
```

## 基础组件库

### Button 组件

```vue
<template>
  <Button variant="primary" size="md" @click="handleClick">
    点击我
  </Button>

  <!-- Variants -->
  <Button variant="primary">主操作</Button>
  <Button variant="secondary">次操作</Button>
  <Button variant="ghost">幽灵按钮</Button>
  <Button variant="danger">危险操作</Button>

  <!-- Sizes -->
  <Button size="sm">小</Button>
  <Button size="md">中</Button>
  <Button size="lg">大</Button>

  <!-- States -->
  <Button disabled>禁用</Button>
  <Button loading>加载中...</Button>
</template>

<script setup>
import Button from '@/components/_base/Button.vue';
</script>
```

### Card 组件

```vue
<template>
  <Card title="卡片标题" shadow-level="md">
    <p>卡片内容</p>
    <template #footer>
      <Button>操作按钮</Button>
    </template>
  </Card>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
</script>
```

### Input 组件

```vue
<template>
  <Input
    v-model="name"
    label="名称"
    placeholder="请输入名称"
    required
    helper-text="输入你的真实名称"
  />

  <Input
    v-model="email"
    type="email"
    label="邮箱"
    error-message="邮箱格式不正确"
  />
</template>

<script setup>
import { ref } from 'vue';
import Input from '@/components/_base/Input.vue';

const name = ref('');
const email = ref('');
</script>
```

## 工具类 CSS 参考

### Flex 布局

```html
<div class="flex flex-center gap-4">
  <div>居中内容</div>
</div>

<div class="flex flex-between">
  <div>左边</div>
  <div>右边</div>
</div>

<div class="flex flex-col flex-1">
  <div>第一行</div>
  <div>第二行</div>
</div>
```

### 文本样式

```html
<div class="text-h1">标题 1</div>
<div class="text-bold text-primary">加粗蓝色文本</div>
<div class="text-truncate">超长文本会被截断...</div>
<div class="text-muted">灰色辅助文本</div>
```

### 颜色

```html
<div class="text-primary">主色文本</div>
<div class="text-success">成功文本</div>
<div class="bg-danger">危险背景</div>
<div class="border border-focus">聚焦边框</div>
```

### 边框和圆角

```html
<div class="border rounded-lg">有边框的圆角容器</div>
<div class="border-t">上边框</div>
<div class="border-dashed rounded-full">虚线圆形</div>
```

### 阴影

```html
<div class="shadow-sm">小阴影</div>
<div class="shadow-md">中阴影</div>
<div class="shadow-lg">大阴影</div>
```

## CSS 变量快速参考

### 颜色变量

```css
--color-primary: #1890ff;
--color-success: #52c41a;
--color-warning: #faad14;
--color-danger: #ff4d4f;

--color-text: #262626;           /* 主文本 */
--color-text-secondary: #434343; /* 次文本 */
--color-bg: #ffffff;             /* 主背景 */
--color-border: #bfbf8f;         /* 边框色 */
```

### 排版变量

```css
--font-size-h1: 32px;
--font-size-body-md: 14px;
--font-size-caption: 12px;

--font-weight-semibold: 600;
--font-weight-medium: 500;

--line-height-tight: 1.35;
--line-height-normal: 1.5;
```

### 间距变量

```css
--spacing-1: 4px;
--spacing-4: 16px;
--spacing-6: 24px;
--spacing-8: 32px;
```

### 圆角变量

```css
--radius-lg: 6px;
--radius-xl: 8px;
--radius-2xl: 12px;
--radius-full: 9999px;
```

### 阴影变量

```css
--shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.05);
--shadow-md: 0 2px 8px rgba(0, 0, 0, 0.06);
--shadow-lg: 0 4px 16px rgba(0, 0, 0, 0.08);
```

## 主题切换（暗黑模式）

### 自动检测系统主题

系统会自动检测用户操作系统的深色模式偏好：

```css
@media (prefers-color-scheme: dark) {
  :root {
    --color-text: #e8e8e8;
    --color-bg: #141414;
  }
}
```

### 编程方式切换主题

```typescript
import { designTokens } from '@/utils/design-tokens';

// 设置主题
designTokens.setThemeMode('dark');    // 深色
designTokens.setThemeMode('light');   // 浅色
designTokens.setThemeMode('auto');    // 跟随系统

// 获取当前主题
const theme = designTokens.getThemeMode(); // 'light' | 'dark'
```

## 在 TypeScript 中使用 Token

```typescript
import { designTokens } from '@/utils/design-tokens';
import { colors, spacing, typography } from '@/theme/*';

// 颜色
const primaryColor = designTokens.primary;
const spacing4 = designTokens.spacing.lg;

// 获取 CSS 变量值
const borderColor = designTokens.getCSSVariable('color-border');

// 设置 CSS 变量
designTokens.setCSSVariable('color-primary', '#ff0000');

// 快速创建响应式样式
const responsiveStyle = {
  padding: 'var(--spacing-4)',
  '@media (max-width: 575px)': {
    padding: 'var(--spacing-3)',
  },
};
```

## 新建组件时的最佳实践

### 1. 使用 CSS 变量代替硬编码颜色

```vue
<style scoped>
/* ❌ 避免 */
.button { color: #1890ff; padding: 16px; }

/* ✅ 推荐 */
.button { 
  color: var(--color-primary);
  padding: var(--spacing-4);
}
</style>
```

### 2. 遵循间距规范

```vue
<style scoped>
/* 使用间距系统的值 */
.card {
  padding: var(--spacing-4);
  margin-bottom: var(--spacing-6);
  gap: var(--spacing-3);
}
</style>
```

### 3. 使用排版工具类

```vue
<template>
  <h2 class="text-h2">标题</h2>
  <p class="text-body-md">正文</p>
  <small class="text-caption">小文字</small>
</template>
```

### 4. 使用工具类简化样式

```vue
<template>
  <!-- 不需要自己写 CSS -->
  <div class="flex flex-center gap-4 p-4 rounded-lg border">
    <div>Flex 容器</div>
  </div>
</template>
```

## 性能优化

### 1. Tree-shaking 优化

Vite 配置已包含 ADM 优化：

```typescript
// vite.config.ts 中
optimizeDeps: {
  include: ['ant-design-mobile'],
}
```

### 2. 按需导入

```typescript
// ✅ 推荐
import Button from '@/components/_base/Button.vue';

// ❌ 避免全量导入
import * as Components from '@/components/_base/index.ts';
```

## 浏览器兼容性

- Chrome/Edge: ✅ 最新 2 个版本
- Firefox: ✅ 最新 2 个版本
- Safari: ✅ 最新 2 个版本
- iOS Safari: ✅ 12+
- Android Chrome: ✅ 最新

## 常见问题

### Q: 如何在深色模式下自定义颜色？

```css
@media (prefers-color-scheme: dark) {
  :root {
    --color-primary: #177ddc;
    --color-text: #e8e8e8;
  }
}
```

### Q: 如何创建自定义组件？

参考 `src/components/_base/Button.vue` 的结构，确保使用 CSS 变量和工具类。

### Q: 如何添加新的间距值？

编辑 `src/theme/spacing.ts`，在 `spacing` 对象中添加新值，然后更新 `src/theme/variables.css`。

### Q: 能否只在某个组件中使用不同的颜色？

可以，使用 CSS 变量覆盖：

```vue
<style scoped>
.custom-section {
  --color-primary: #ff0000;
}
</style>
```

## 贡献指南

修改设计系统时：

1. 优先修改 `/src/theme/` 中的 TypeScript 定义
2. 同步更新 `/src/theme/variables.css` 中的 CSS 变量
3. 更新此文档
4. 在所有断点上测试响应式效果

## 相关资源

- [Ant Design 官方颜色系统](https://ant.design/docs/spec/colors-cn)
- [Ant Design Mobile 文档](https://mobile.ant.design/zh)
- [CSS 变量文档](https://developer.mozilla.org/zh-CN/docs/Web/CSS/--*)

---

**版本**: 1.0.0 | **更新**: 2024/01/15 | **作者**: AC_FS32 Team
