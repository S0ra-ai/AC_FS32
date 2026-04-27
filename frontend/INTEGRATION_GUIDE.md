/**
 * 设计系统 - 集成指南
 * AC_FS32 项目的 Ant Design Mobile 迁移完整文档
 */

# Ant Design Mobile 设计系统 - 集成指南

## 🎯 项目现状

✅ **已完成**:
- npm 依赖安装（ant-design-mobile, @ant-design/icons-vue）
- Vite 配置更新（alias, optimizeDeps）
- TypeScript paths 配置（已存在）
- 完整的设计系统文件结构
- 颜色、排版、间距系统定义
- CSS 变量系统（含暗黑模式）
- 全局样式（reset, global, utilities, responsive）
- 基础组件库（Button, Card, Input）
- 布局组件（ResponsiveLayout）
- Token 管理工具
- 完整文档和示例

## 📦 依赖安装

### 步骤 1：安装依赖

```bash
cd frontend
npm install
```

这会安装：
- `ant-design-mobile@^5.32.0` - 组件库
- `@ant-design/icons-vue@^7.0.1` - 图标库

### 步骤 2：验证安装

```bash
npm ls ant-design-mobile @ant-design/icons-vue
```

预期输出：
```
├── ant-design-mobile@5.32.0
└── @ant-design/icons-vue@7.0.1
```

## 🏗️ 文件结构验证

确保以下文件已创建：

### 主题系统

- ✅ `src/theme/colors.ts` - 颜色定义
- ✅ `src/theme/typography.ts` - 排版规则
- ✅ `src/theme/spacing.ts` - 间距系统
- ✅ `src/theme/variables.css` - CSS 变量
- ✅ `src/theme/overrides.ts` - ADM 定制
- ✅ `src/theme/DESIGN_SYSTEM.md` - 系统文档

### 样式系统

- ✅ `src/styles/global.css` - 全局样式
- ✅ `src/styles/utilities.css` - 工具类
- ✅ `src/styles/responsive.css` - 响应式规则

### 基础组件

- ✅ `src/components/_base/Button.vue` - 按钮
- ✅ `src/components/_base/Card.vue` - 卡片
- ✅ `src/components/_base/Input.vue` - 输入框

### 布局组件

- ✅ `src/components/_layout/ResponsiveLayout.vue` - 响应式容器

### 工具

- ✅ `src/utils/design-tokens.ts` - Token 管理

## 🔧 配置文件验证

### vite.config.ts

```typescript
import { defineConfig } from "vite";
import uni from "@dcloudio/vite-plugin-uni";
import path from "path";

export default defineConfig({
  plugins: [uni()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  optimizeDeps: {
    include: ["ant-design-mobile"],
  },
});
```

✅ 已更新

### tsconfig.json

```json
{
  "compilerOptions": {
    "paths": {
      "@/*": ["./src/*"]
    }
  }
}
```

✅ 已存在

### package.json

```json
{
  "dependencies": {
    "ant-design-mobile": "^5.32.0",
    "@ant-design/icons-vue": "^7.0.1"
  }
}
```

✅ 已更新

## 🎨 设计系统快速参考

### 颜色使用

```typescript
import { colors, textColors, bgColors } from '@/theme/colors';

// 在 Vue 组件中
<style>
.element {
  color: var(--color-primary);      /* CSS 变量方式 */
  background: var(--color-bg);
}
</style>

// 在 TypeScript 中
const primaryColor = colors.primary;  // '#1890ff'
```

### 排版使用

```html
<h1 class="text-h1">标题 1</h1>
<p class="text-body-md">正文内容</p>
<small class="text-caption">辅助文本</small>
```

### 间距使用

```html
<div class="p-4 m-4 gap-3">
  间距工具类使用
</div>

<!-- CSS 变量方式 -->
<style>
.element { padding: var(--spacing-4); }
</style>
```

### 响应式设计

```html
<!-- 工具类 -->
<div class="hidden-mobile">仅桌面显示</div>
<div class="grid-2">2 列布局（576px+）</div>
<div class="grid-4">4 列布局（1200px+）</div>

<!-- CSS 媒体查询 -->
<style>
@media (max-width: 575px) { /* mobile */ }
@media (min-width: 576px) { /* tablet */ }
@media (min-width: 768px) { /* desktop */ }
</style>
```

## 📱 组件使用示例

### Button 组件

```vue
<template>
  <!-- 基础用法 -->
  <Button @click="handleClick">点击</Button>

  <!-- 不同样式 -->
  <Button variant="primary">主操作</Button>
  <Button variant="secondary">次操作</Button>
  <Button variant="ghost">幽灵</Button>
  <Button variant="danger">删除</Button>

  <!-- 不同尺寸 -->
  <Button size="sm">小</Button>
  <Button size="md">中</Button>
  <Button size="lg">大</Button>

  <!-- 加载状态 -->
  <Button loading :disabled="loading">提交中...</Button>

  <!-- 禁用状态 -->
  <Button disabled>禁用</Button>
</template>

<script setup>
import Button from '@/components/_base/Button.vue';
import { ref } from 'vue';

const loading = ref(false);
const handleClick = async () => {
  loading.value = true;
  await new Promise(r => setTimeout(r, 2000));
  loading.value = false;
};
</script>
```

### Card 组件

```vue
<template>
  <Card title="卡片标题" shadow-level="md">
    <p>卡片内容</p>
    <template #footer>
      <Button>操作</Button>
    </template>
  </Card>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
import Button from '@/components/_base/Button.vue';
</script>
```

### Input 组件

```vue
<template>
  <Input
    v-model="username"
    label="用户名"
    placeholder="请输入用户名"
    required
    helper-text="3-20 个字符"
  />

  <Input
    v-model="email"
    type="email"
    label="邮箱"
    :error-message="emailError"
  />
</template>

<script setup>
import Input from '@/components/_base/Input.vue';
import { ref, computed } from 'vue';

const username = ref('');
const email = ref('');
const emailError = computed(() => {
  return email.value && !email.value.includes('@') ? '邮箱格式不正确' : '';
});
</script>
```

### ResponsiveLayout 组件

```vue
<template>
  <ResponsiveLayout
    layout="sidebar"
    show-header
    :show-footer="false"
  >
    <!-- 侧边栏（桌面端） -->
    <template #sidebar>
      <nav class="sidebar-nav">
        <a href="#">菜单项 1</a>
        <a href="#">菜单项 2</a>
      </nav>
    </template>

    <!-- 顶部栏 -->
    <template #header>
      <div class="flex flex-between">
        <h1>页面标题</h1>
        <Button>操作</Button>
      </div>
    </template>

    <!-- 主内容（默认 slot） -->
    <div class="flex flex-col gap-4">
      <Card title="内容卡片">
        <p>这是主内容区域</p>
      </Card>
    </div>

    <!-- 底部导航（移动端） -->
    <template #tabbar>
      <div class="flex flex-between gap-2">
        <Button class="flex-1">标签 1</Button>
        <Button class="flex-1">标签 2</Button>
      </div>
    </template>
  </ResponsiveLayout>
</template>

<script setup>
import ResponsiveLayout from '@/components/_layout/ResponsiveLayout.vue';
import Card from '@/components/_base/Card.vue';
import Button from '@/components/_base/Button.vue';
</script>
```

## 🌙 暗黑模式

### 自动检测（推荐）

系统会自动检测用户操作系统的深色模式偏好，无需额外配置。

### 编程式控制

```typescript
import { designTokens } from '@/utils/design-tokens';

// 设置为深色模式
designTokens.setThemeMode('dark');

// 设置为浅色模式
designTokens.setThemeMode('light');

// 跟随系统（默认）
designTokens.setThemeMode('auto');

// 获取当前主题
const isDark = designTokens.getThemeMode() === 'dark';
```

## 🧪 测试清单

### 本地测试

```bash
# 1. 安装依赖
npm install

# 2. 启动开发服务器
npm run dev:h5

# 3. 在浏览器中测试
# - 打开 http://localhost:9000
# - 检查样式是否正确应用
# - 测试响应式（F12 开发者工具）
# - 测试暗黑模式（系统偏好）
```

### 验收标准

- [ ] 页面能正常加载，无样式错误
- [ ] 颜色正确显示（主色、中性色、功能色）
- [ ] 排版清晰（标题、正文、辅助文本）
- [ ] 间距均衡（符合 4px 网格）
- [ ] 响应式工作正常（移动端/平板/桌面）
- [ ] 暗黑模式切换流畅
- [ ] 基础组件可交互
- [ ] 没有控制台错误

### 测试用例

#### 色彩系统测试

```vue
<template>
  <div class="flex flex-col gap-4 p-4">
    <!-- 主色调 -->
    <div class="bg-primary text-white p-4">主色调</div>
    <div class="bg-success text-white p-4">成功色</div>
    <div class="bg-warning text-white p-4">警告色</div>
    <div class="bg-danger text-white p-4">危险色</div>

    <!-- 中性色 -->
    <div class="flex gap-2">
      <div class="flex-1 bg-light p-4">浅灰</div>
      <div class="flex-1 bg-light p-4">浅灰</div>
    </div>
  </div>
</template>
```

#### 排版测试

```vue
<template>
  <div class="p-4">
    <h1 class="text-h1">标题 1</h1>
    <h2 class="text-h2">标题 2</h2>
    <p class="text-body-lg">大正文</p>
    <p class="text-body-md">中正文</p>
    <p class="text-body-sm">小正文</p>
    <p class="text-caption">标题</p>
  </div>
</template>
```

#### 间距测试

```vue
<template>
  <div class="p-4">
    <div class="mb-4 p-2 border">m-4 mb-4</div>
    <div class="mb-6 p-4 border">p-4 mb-6</div>
    <div class="flex gap-4">
      <div class="flex-1 border p-3">gap-4</div>
      <div class="flex-1 border p-3">间距</div>
    </div>
  </div>
</template>
```

#### 响应式测试

```vue
<template>
  <div class="p-4">
    <!-- 在不同宽度下测试显示 -->
    <div class="grid-2 gap-4">
      <div class="border p-4">2 列 (576px+)</div>
      <div class="border p-4">2 列 (576px+)</div>
    </div>
    <div class="grid-4 gap-4">
      <div class="border p-4">4 列 (1200px+)</div>
      <div class="border p-4">4 列 (1200px+)</div>
      <div class="border p-4">4 列 (1200px+)</div>
      <div class="border p-4">4 列 (1200px+)</div>
    </div>
  </div>
</template>
```

## 📚 文档导航

- **[设计系统完整指南](./DESIGN_SYSTEM.md)** - 详细使用说明和最佳实践
- **[Ant Design Mobile 官方文档](https://mobile.ant.design/zh)** - 组件库文档
- **[Ant Design 色彩系统](https://ant.design/docs/spec/colors-cn)** - 色彩设计规范

## 🚀 后续工作

### Phase 1: 核心迁移（已完成）
- ✅ 设计系统基础建设
- ✅ CSS 变量和工具类
- ✅ 基础组件库
- ✅ 响应式规则

### Phase 2: 组件扩展（待做）
- [ ] Select/Dropdown 选择器
- [ ] Modal/Dialog 对话框
- [ ] Toast/Notification 通知
- [ ] Tabs 标签页
- [ ] Form 表单容器
- [ ] Pagination 分页
- [ ] Switch 开关
- [ ] Checkbox/Radio 单复选

### Phase 3: 页面迁移（待做）
- [ ] 登录页面迁移
- [ ] 首页迁移
- [ ] 设备页面迁移
- [ ] 设置页面迁移

### Phase 4: 优化和测试（待做）
- [ ] 性能测试和优化
- [ ] 跨浏览器兼容性测试
- [ ] 无障碍访问 (A11y) 检查
- [ ] 图表和数据可视化组件

## 🐛 常见问题排查

### Q: 样式未生效

**A:** 检查以下几点：
1. 确保 `App.vue` 中导入了全局样式
2. 检查 CSS 变量是否正确定义（F12 检查元素样式）
3. 清除浏览器缓存

### Q: 组件导入错误

**A:**
1. 确认组件文件路径正确
2. 检查 `@/` alias 是否配置正确
3. 重启开发服务器

### Q: 响应式不工作

**A:**
1. 确保 HTML meta viewport 正确：`<meta name="viewport" content="width=device-width, initial-scale=1">`
2. 检查媒体查询断点值
3. 在浏览器 F12 中切换设备模式测试

### Q: 暗黑模式不切换

**A:**
1. 检查系统深色模式偏好设置
2. 使用 `designTokens.setThemeMode()` 手动设置
3. 清除浏览器 localStorage

## 📞 获取帮助

- 查看 `src/theme/DESIGN_SYSTEM.md` 详细文档
- 参考 `src/components/_base/` 中的示例组件
- 检查本指南的常见问题部分

---

**版本**: 1.0.0 | **更新**: 2024/01/15
