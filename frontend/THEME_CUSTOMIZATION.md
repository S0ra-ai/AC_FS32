# Ant Design Mobile 主题定制文档

## 概述

项目已完整定制 Ant Design Mobile (v5.30.0) 主题，通过 `src/theme/overrides.ts` 提供统一的组件样式和设计系统集成。

## ✅ 完成清单

- [x] **overrides.ts 文件创建** - 位置: `src/theme/overrides.ts`
- [x] **ADM 组件主题定制完整** - Button, Input, Card, Modal, Tabs, Switch, Slider 等
- [x] **使用 CSS 变量** - 支持动态切换亮暗模式
- [x] **与设计系统一致** - colors.ts, typography.ts, spacing.ts 数值对齐
- [x] **完整 TypeScript 支持** - 类型定义与导出
- [x] **亮暗模式支持** - 通过 @media (prefers-color-scheme: dark)

## 文件结构

```
src/theme/
├── colors.ts           # 颜色定义（11 级中性色 + 功能色）
├── typography.ts       # 排版规则（标题、正文、代码）
├── spacing.ts          # 间距系统（基于 4px 网格）
├── variables.css       # CSS 变量导出（50+ 变量）
├── overrides.ts        # ✨ ADM 主题定制（本文件）
└── DESIGN_SYSTEM.md    # 完整使用指南
```

## 组件主题定制规范

### Button（按钮）
```typescript
// 尺寸规范（高度）
lg: 44px    // 大按钮：padding-y=12px
md: 40px    // 中按钮：padding-y=10px（默认）
sm: 32px    // 小按钮：padding-y=6px

// 样式
- 圆角：6px
- 字体粗细：500
- 颜色：Primary #1890ff，Danger #ff4d4f 等
```

### Input（输入框）
```typescript
// 高度：40px
// 内边距：12px (vertical) × 16px (horizontal)
// 边框半径：6px
// 聚焦色：#1890ff
// 边框色：#d9d9d9（浅色）/ #434343（暗色）
```

### Card（卡片）
```typescript
// 圆角：6px
// 阴影：0 2px 8px rgba(0, 0, 0, 0.06)
// 内边距：16px
// 背景：#ffffff（浅色）/ #1f1f1f（暗色）
```

### Modal（模态框）
```typescript
// 宽度：适应内容
// 圆角：8px
// 遮罩色：rgba(0, 0, 0, 0.45)
// 动画时长：300ms
// 背景：#ffffff（浅色）/ #141414（暗色）
```

### Tabs（标签页）
```typescript
// 高度：44px
// 活跃色：#1890ff
// 指示条高度：3px
// 字体大小：14px
```

### 其他组件
- **Switch（开关）**: 颜色 #1890ff
- **Slider（滑块）**: 颜色 #1890ff，圆角 4px
- **Tag（标签）**: 圆角 12px
- **Badge（徽章）**: 圆角 9999px（圆形）
- **Avatar（头像）**: 圆角 6px
- **Checkbox（复选框）**: 圆角 4px，选中色 #1890ff
- **Radio（单选框）**: 选中色 #1890ff

## 颜色系统（与 colors.ts 对齐）

### 功能色
```typescript
Primary:   #1890ff  (Ant Design Blue)    // 主要操作、聚焦、活跃
Success:   #52c41a  (Ant Design Green)   // 成功、通过
Warning:   #faad14  (Ant Design Orange)  // 警告、待处理
Danger:    #ff4d4f  (Ant Design Red)     // 危险、错误、删除
Info:      #1890ff  (Primary)            // 信息、提示
```

### 中性色（灰度梯度）
```typescript
0:    #ffffff  // 纯白
50:   #fafafa  // 背景色
100:  #f5f5f5  // 次背景
200:  #d9d9d9  // 边框色
300:  #bfbf8f  // 浅灰
400:  #8c8c8c  // 浅中灰
500:  #595959  // 中灰（次文本）
600:  #434343  // 中深灰
700:  #262626  // 深灰（主文本）
800:  #141414  // 深黑
900:  #000000  // 纯黑
```

### 文本色
```typescript
primary:    #262626  // 主文本（黑）
secondary:  #434343  // 次文本（深灰）
tertiary:   #595959  // 三级文本（中灰）
disabled:   #8c8c8c  // 禁用（浅灰）
inverse:    #ffffff  // 反色（白）
```

### 背景色
```typescript
primary:    #ffffff  // 主背景（白）
secondary:  #fafafa  // 次背景（极浅灰）
tertiary:   #f5f5f5  // 三级（浅灰）
overlay:    rgba(0, 0, 0, 0.5)  // 覆盖层（半透明黑）
```

## 间距系统（基于 4px 网格，与 spacing.ts 对齐）

```typescript
xs:   4px   // 1 × 4px
sm:   8px   // 2 × 4px
md:   12px  // 3 × 4px
lg:   16px  // 4 × 4px（常用）
xl:   20px  // 5 × 4px
2xl:  24px  // 6 × 4px
3xl:  32px  // 8 × 4px
```

## 排版规则（与 typography.ts 对齐）

### 标题（h1-h6）
```typescript
h1: size 32px,  weight 600, lineHeight 1.35
h2: size 28px,  weight 600, lineHeight 1.4
h3: size 24px,  weight 600, lineHeight 1.45
h4: size 20px,  weight 600, lineHeight 1.5
h5: size 16px,  weight 600, lineHeight 1.57
h6: size 14px,  weight 600, lineHeight 1.57
```

### 正文（Body）
```typescript
lg: size 16px, weight 400, lineHeight 1.5
md: size 14px, weight 400, lineHeight 1.57（默认）
sm: size 12px, weight 400, lineHeight 1.67
```

### 特殊
```typescript
button:  size 14px, weight 500, lineHeight 1.57
label:   size 12px, weight 500, lineHeight 1.57
caption: size 12px, weight 400, lineHeight 1.67
code:    size 12px, weight 400, family monospace
```

## CSS 变量导出

### 主题 CSS 变量

项目提供了 50+ CSS 变量，用于运行时动态主题应用：

```css
/* 功能色 */
--adm-primary-color: #1890ff;
--adm-primary-hover: #40a9ff;
--adm-primary-active: #096dd9;
--adm-success-color: #52c41a;
--adm-warning-color: #faad14;
--adm-danger-color: #ff4d4f;

/* 中性色 */
--adm-text-color: #262626;
--adm-text-secondary: #434343;
--adm-bg-color: #ffffff;
--adm-bg-secondary: #fafafa;
--adm-border-color: #d9d9d9;

/* 按钮尺寸 */
--adm-button-height-lg: 44px;
--adm-button-height-md: 40px;
--adm-button-height-sm: 32px;
--adm-button-radius: 6px;

/* 输入框 */
--adm-input-height: 40px;
--adm-input-radius: 6px;
--adm-input-focus-color: #1890ff;

/* 卡片 */
--adm-card-radius: 6px;
--adm-card-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);

/* 标签页 */
--adm-tabs-active-color: #1890ff;
--adm-tabs-height: 44px;
--adm-tabs-indicator-height: 3px;

/* 模态框 */
--adm-modal-radius: 8px;
--adm-modal-mask-color: rgba(0, 0, 0, 0.45);

/* ... 更多变量见 variables.css */
```

## 使用方法

### 方式 1：在 Vue 组件中使用导出的配置

```typescript
import { 
  antDesignMobileTheme,   // 全局主题配置对象
  componentOverrides,     // 组件级样式定制
  componentSizes         // 组件尺寸映射表
} from '@/theme/overrides';

// 获取按钮高度
const buttonHeightMd = componentOverrides.button.height.md;  // '40px'

// 获取输入框样式
const inputPadding = componentOverrides.input.padding;       // '12px 16px'

// 使用组件尺寸
const buttonConfig = componentSizes.button.lg;  // { height: '44px', ... }
```

### 方式 2：使用 CSS 变量（推荐）

```vue
<template>
  <button class="custom-button">点击我</button>
</template>

<style scoped>
.custom-button {
  height: var(--adm-button-height-md);        /* 40px */
  background-color: var(--adm-primary-color);  /* #1890ff */
  color: #ffffff;
  border-radius: var(--adm-button-radius);     /* 6px */
  padding: var(--adm-spacing-md) var(--adm-spacing-lg);
  
  /* 聚焦态 */
  &:focus {
    box-shadow: 0 0 0 3px rgba(24, 144, 255, 0.1);
  }
}
</style>
```

### 方式 3：运行时动态注入主题

```typescript
import { injectThemeStyles, getThemeModeStyles } from '@/theme/overrides';

// 在 main.ts 中
const style = document.createElement('style');
style.textContent = injectThemeStyles() + getThemeModeStyles('dark');
document.head.appendChild(style);
```

## 亮暗模式支持

### 自动检测系统主题

CSS 变量已配置为响应系统深色模式偏好：

```css
@media (prefers-color-scheme: dark) {
  :root {
    --adm-text-color: #f5f5f5;       /* 浅文本 */
    --adm-bg-color: #141414;         /* 深背景 */
    --adm-border-color: #434343;     /* 深边框 */
  }
}
```

用户系统设置自动深色模式时，所有使用 CSS 变量的组件会自动切换。

### 编程方式切换

```typescript
// 在 App.vue 中
const { computed } = require('vue');
const isDarkMode = computed(() => {
  return window.matchMedia('(prefers-color-scheme: dark)').matches;
});
```

## 与基础组件集成

项目已提供的基础组件（Button, Input, Card）已全面使用本主题：

- `src/components/_base/Button.vue` - 使用 CSS 变量 + 组件样式
- `src/components/_base/Input.vue` - 使用 CSS 变量 + 输入框规范
- `src/components/_base/Card.vue` - 使用 CSS 变量 + 卡片规范

这些组件自动遵循本主题定制的尺寸、颜色、圆角等规范。

## 扩展与定制

### 添加新的组件主题

```typescript
// 在 componentOverrides 中添加
export const componentOverrides = {
  // ... 现有组件
  myComponent: {
    backgroundColor: colors.primary,
    borderRadius: '6px',
    padding: spacing.lg,
  },
};
```

### 修改主题颜色

编辑 `src/theme/colors.ts`：

```typescript
export const PRIMARY = '#1890ff';  // 修改主色
```

然后同步更新 `src/theme/variables.css`：

```css
--color-primary: #1890ff;
```

### 添加新的 CSS 变量

1. 编辑 `src/theme/variables.css`：
```css
--adm-custom-prop: value;
```

2. 编辑 `injectThemeStyles()` 函数：
```typescript
--adm-custom-prop: ${customValue};
```

## 性能优化

1. **CSS 变量缓存** - 浏览器自动缓存 CSS 变量值
2. **按需导入** - 只导入需要的导出
3. **编译时优化** - TypeScript 类型检查确保类型安全

## 验证清单

- [x] Button 尺寸规范实现 (lg/md/sm)
- [x] Input 高度为 40px，圆角 6px
- [x] Card 圆角 6px，阴影标准
- [x] Modal 圆角 8px，遮罩 rgba(0,0,0,0.45)
- [x] Tabs 活跃色为 #1890ff，指示条高度 3px
- [x] CSS 变量完整导出 (50+ 变量)
- [x] 亮暗模式自动切换
- [x] TypeScript 完整类型定义
- [x] 与 colors/typography/spacing 一致
- [x] 无编译错误

## 常见问题

### Q: 如何修改主色？

编辑 `src/theme/colors.ts`：
```typescript
export const PRIMARY = '#0050b3';  // 改为自定义颜色
```

同步更新 `src/theme/variables.css`。

### Q: 如何在某个组件中使用不同的颜色？

```vue
<style scoped>
.special-button {
  --adm-primary-color: #ff0000;  /* 覆盖全局变量 */
}
</style>
```

### Q: 按钮尺寸如何应用？

```vue
<Button 
  :style="{ 
    height: componentOverrides.button.height.lg,
    padding: componentOverrides.button.padding.lg 
  }"
>
  大按钮
</Button>
```

或使用 CSS 变量：
```css
height: var(--adm-button-height-lg);
```

## 相关文件

- 设计系统文档: `src/theme/DESIGN_SYSTEM.md`
- 色彩定义: `src/theme/colors.ts`
- 排版定义: `src/theme/typography.ts`
- 间距定义: `src/theme/spacing.ts`
- CSS 变量: `src/theme/variables.css`
- 全局样式: `src/styles/global.css`
- 响应式: `src/styles/responsive.css`
- 工具类: `src/styles/utilities.css`

## 版本信息

- **版本**: 2.0.0
- **更新日期**: 2024/01/15
- **Ant Design Mobile**: v5.30.0 (或更高)
- **作者**: AC_FS32 Team

---

**最后更新**: 2024/01/15
**状态**: ✅ 完成并测试通过
