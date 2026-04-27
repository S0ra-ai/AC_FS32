# 智巡 ZhiXun — 设计令牌（Design Tokens, DS-01）

> iOS HIG 风格的统一视觉令牌系统。所有组件、页面禁止硬编码颜色 / 字号 / 圆角 / 间距，必须通过 CSS 变量或 TypeScript 常量引用。

## 文件结构

```
frontend/src/theme/
├── tokens.ts            # TypeScript 常量 + 严格类型（含联合类型导出）
├── tokens.scss          # CSS 变量入口（:root，Light 默认）
├── dark.scss            # Dark 模式覆盖（含 prefers-color-scheme 自动跟随）
├── index.ts             # 主题切换 API + useTheme composable
├── README.md            # 本文件
└── __demo__/
    └── Tokens.vue       # 可视化预览页（开发者本地手动 import）
```

## 接入方式

### 1. SCSS 引用（CSS 变量，推荐 99% 场景）

`frontend/src/main.ts` 已自动引入 `tokens.scss` + `dark.scss` + `typography.scss`，组件内直接使用即可：

```vue
<style lang="scss" scoped>
.card {
  background: var(--bg-primary);
  color: var(--text-primary);
  border: 1px solid var(--separator);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-md);
  padding: var(--spacing-16);
  font-size: var(--font-size-body);
  line-height: var(--line-height-body);
  transition: background var(--duration-fast) var(--easing-ios);
}

.card:hover {
  background: var(--fill-primary);
}
</style>
```

> ⚠️ **严禁硬编码颜色**到组件 SCSS。需要新色时先在 `tokens.scss` 与 `tokens.ts` 中扩展。

### 2. TypeScript 常量引用（仅当需要在 JS/TS 计算时）

```ts
import { tokens, brand, typography, useTheme } from '@/theme'

console.log(tokens.brand.primary)         // '#007AFF'
console.log(typography.headline.fontSize) // 17
```

## 主题切换 API

```ts
import { applyTheme, getCurrentTheme, getThemePreference, useTheme } from '@/theme'

// 1. 命令式切换（Settings 页面按钮）
applyTheme('dark')   // 'light' | 'dark' | 'auto'

// 2. 当前实际生效
getCurrentTheme()    // 'light' | 'dark'

// 3. 用户偏好（含 auto）
getThemePreference() // 'light' | 'dark' | 'auto'

// 4. Composable（响应式）
const { preference, current, setTheme } = useTheme()
// preference: Ref<'light'|'dark'|'auto'>  只读
// current:    Ref<'light'|'dark'>          只读
// setTheme:   (mode) => void
```

`App.vue` 的 `onLaunch` 已自动从 `localStorage['zhixun:theme']` 恢复偏好；首次访问默认 `auto`，跟随系统。

## 优先级（深色生效规则）

```
[data-theme="dark"]   → 强制 Dark
[data-theme="light"]  → 强制 Light（拦截系统 Dark）
未设置 data-theme     → 跟随 prefers-color-scheme
```

## 令牌速查表

### Brand（品牌色 — iOS System Blue）

| Token | 值 | CSS 变量 | 用途 |
|---|---|---|---|
| `brand.primary` | `#007AFF` | `--brand-primary` | 主品牌色 |
| `brand.primaryHover` | `#0A84FF` | `--brand-primary-hover` | hover 态 |
| `brand.primaryActive` | `#0066D6` | `--brand-primary-active` | active 态 |
| `brand.accent` | `#5AC8FA` | `--brand-accent` | 次级强调 |

### Neutral（中性色 — Light / Dark 自动切换）

| 用途 | CSS 变量 | Light | Dark |
|---|---|---|---|
| 主背景 | `--bg-primary` | `#FFFFFF` | `#000000` |
| 次背景 | `--bg-secondary` | `#F2F2F7` | `#1C1C1E` |
| 三级背景 | `--bg-tertiary` | `#FFFFFF` | `#2C2C2E` |
| 主文本 | `--text-primary` | `#000` | `#FFF` |
| 次文本 | `--text-secondary` | `rgba(60,60,67,.60)` | `rgba(235,235,245,.60)` |
| 三级文本 | `--text-tertiary` | `rgba(60,60,67,.30)` | `rgba(235,235,245,.30)` |
| 分隔线 | `--separator` | `rgba(60,60,67,.29)` | `rgba(84,84,88,.65)` |
| 填充 | `--fill-primary` | `rgba(120,120,128,.20)` | `rgba(120,120,128,.36)` |

### Material（毛玻璃）

```css
.navbar {
  background: var(--material-chrome);
  backdrop-filter: var(--backdrop-filter);
  -webkit-backdrop-filter: var(--backdrop-filter);
}
```

四档：`--material-thin` / `--material-regular` / `--material-thick` / `--material-chrome`。

### Typography（字号梯度，单位 px）

| Style | size/line/weight/letter | CSS 变量前缀 | Utility Class |
|---|---|---|---|
| largeTitle | 34/41/700/0.37 | `--font-size-large-title` | `.text-largeTitle` |
| title1 | 28/34/700/0.36 | `--font-size-title-1` | `.text-title1` |
| title2 | 22/28/700/0.35 | `--font-size-title-2` | `.text-title2` |
| title3 | 20/25/600/0.38 | `--font-size-title-3` | `.text-title3` |
| headline | 17/22/600/-0.43 | `--font-size-headline` | `.text-headline` |
| body | 17/22/400/-0.43 | `--font-size-body` | `.text-body` |
| callout | 16/21/400/-0.32 | `--font-size-callout` | `.text-callout` |
| subhead | 15/20/400/-0.24 | `--font-size-subhead` | `.text-subhead` |
| footnote | 13/18/400/-0.08 | `--font-size-footnote` | `.text-footnote` |
| caption1 | 12/16/400/0 | `--font-size-caption-1` | `.text-caption1` |
| caption2 | 11/13/400/0.07 | `--font-size-caption-2` | `.text-caption2` |

字体栈：`--font-family-sans`（SF Pro 回退，与 `--font-system` 等价）/ `--font-family-mono`（SF Mono 回退，与 `--font-mono` 等价）。

字重梯度（DS-02）：

| Token | 值 | CSS 变量 |
|---|---|---|
| `fontWeight.regular` | 400 | `--font-weight-regular` |
| `fontWeight.medium` | 500 | `--font-weight-medium` |
| `fontWeight.semibold` | 600 | `--font-weight-semibold` |
| `fontWeight.bold` | 700 | `--font-weight-bold` |

#### Type Ramp 工具类（DS-02）

`frontend/src/theme/typography.scss` 提供 11 档字号工具类（`.text-largeTitle`…`.text-caption2`），每个类一次性设置 font-family / font-size / line-height / font-weight / letter-spacing。该文件已由 `main.ts` 全局引入，业务组件可直接使用。

用法示例：

```vue
<template>
  <view class="card">
    <text class="text-headline">设备状态</text>
    <text class="text-body">小车 #001 正在巡检</text>
    <text class="text-footnote">最近上线 3 分钟前</text>
  </view>
</template>
```

或者通过 CSS 变量直接组合（更细粒度）：

```scss
.custom-label {
  font-family: var(--font-family-sans);
  font-size: var(--font-size-headline);
  line-height: var(--line-height-headline);
  font-weight: var(--font-weight-medium);   // 强调用 medium 替代 semibold
  letter-spacing: var(--letter-spacing-headline);
}
```

或在 TS / Composable 中：

```ts
import { typography, fontWeight, fontFamily } from '@/theme'

console.log(typography.headline) // { fontSize: 17, lineHeight: 22, fontWeight: 600, letterSpacing: -0.43 }
console.log(fontWeight.medium)   // 500
console.log(fontFamily.sans)     // '-apple-system, BlinkMacSystemFont, "SF Pro Display", ...'
```

### Icon（DS-03 Lucide）

统一使用 `frontend/src/components/_base/Icon.vue` 包装 Lucide 图标，业务组件传语义化 `name`，不要继续把 emoji 当作导航、状态或操作图标。

```vue
<script setup lang="ts">
import BaseIcon from '@/components/_base/Icon.vue'
</script>

<template>
  <BaseIcon name="device" :size="24" title="设备" />
  <BaseIcon name="refresh" :size="18" aria-hidden />
</template>
```

当前 curated map 覆盖机器人产品常用语义：`home`、`device`、`map`、`message`、`settings`、`alert`、`battery`、`wifi`、`activity`、`play`、`pause`、`stop`、`mic`、`volume`、`camera`、`navigation`、`shield`、`refresh`、`check`、`x`、`chevron`。需要新增图标时，先扩展 `Icon.vue` 的 map，避免页面直接从 `lucide-vue-next` 散落导入。


### Core Components（DS-04）

基础组件统一从 `@/components/_base` 导入，优先使用 DS-01/02 CSS 变量和 DS-03 `BaseIcon`，避免页面散落自定义 iOS 样式。

```vue
<script setup lang="ts">
import { AppNavBar, Card, ListSection, ListRow, Switch, TabBar } from '@/components/_base'
import type { TabBarItem } from '@/components/_base'

const tabs: TabBarItem[] = [
  { key: 'home', label: '首页', icon: 'home' },
  { key: 'device', label: '设备', icon: 'device', badge: 2 },
]
</script>

<template>
  <AppNavBar title="智巡" subtitle="在线" />
  <Card title="设备状态" frosted>
    <ListSection title="控制">
      <ListRow title="安全模式" icon="shield">
        <template #trailing><Switch :model-value="true" /></template>
      </ListRow>
    </ListSection>
  </Card>
  <TabBar model-value="home" :items="tabs" />
</template>
```

DS-04 组件清单：`AppNavBar`、`TabBar`、`Sheet`、`SegmentedControl`、`ListSection`、`ListRow`、`Switch`、`ContextMenu`、`Card`、`ToastBridge`、`EmptyState`、`Skeleton`、`Avatar`、`Badge`、`ProgressRing`、`ChartCard`，以及既有 `Button`、`Input`、`BaseIcon`。`Demo.vue` 仅供本地手动 import，不接入正式路由。

### Radius

| Token | 值 | CSS |
|---|---|---|
| xs / sm / md / lg / xl / xxl / pill | 4 / 8 / 10 / 14 / 18 / 22 / 9999 | `--radius-{key}` |

### Spacing（4px 基准）

`0,2,4,8,12,16,20,24,32,40,48,64` → `--spacing-{n}`

### Shadow

`--shadow-sm | --shadow-md | --shadow-lg | --shadow-xl`（Dark 模式下自动加深）

### Motion

| 时长 | CSS |
|---|---|
| instant 100ms / fast 200ms / normal 300ms / slow 450ms | `--duration-{key}` |

| 缓动 | CSS |
|---|---|
| standard / spring / ios | `--easing-{key}` |

## 本地预览 Demo

不接入正式路由。开发者临时在某测试页 import：

```vue
<script setup lang="ts">
import TokensDemo from '@/theme/__demo__/Tokens.vue'
</script>
<template><TokensDemo /></template>
```

页面顶部三段控件可切换 Light/Dark/Auto。

## 关于 `rpx` vs `px`

**令牌全部用 px**（统一基准），uni-app 组件内若需要 rpx 缩放，自行在组件层换算（推荐对 H5/小程序用 px 直出，仅在 nvue/原生 App 端考虑 rpx）。

## 与旧文件的关系

`theme/variables.css`、`colors.ts`、`typography.ts`、`spacing.ts`、`overrides.ts` 是 v1.34 Ant Design Mobile 主题方案的产物，**保留但不再演进**。新组件（DS-04 起）一律使用 `tokens.ts` / `tokens.scss`。后续重写完成后再统一归档到 `bak/`。
