<!--
  Input 组件验证文档
  检查所有功能是否正常工作
-->

# Input 输入框组件 - 验证清单

## 基本信息

- **文件路径**: `frontend/src/components/_base/Input.vue`
- **演示文件**: `frontend/src/components/_base/Input.demo.vue`
- **版本**: 1.1.0
- **上次更新**: 2024/01/XX

---

## 功能验证清单

### ✅ Props 支持

- [x] `modelValue` (string) - v-model 双向绑定
- [x] `type` - 支持 text | password | email | number | tel | url
- [x] `placeholder` - 占位符文本
- [x] `disabled` - 禁用状态
- [x] `readonly` - 只读状态
- [x] `maxlength` - 最大长度限制
- [x] `clearable` - 显示清除按钮
- [x] `size` - 支持 sm | md | lg 尺寸
- [x] `status` - 支持 default | success | error | warning 状态
- [x] `label` - 标签文本
- [x] `required` - 必填标记 (显示红色星号)
- [x] `helperText` - 帮助文本（灰色小字）
- [x] `errorMessage` - 错误消息（红色，优先显示）
- [x] `icon` - 前置 VNode 图标
- [x] `showCharCount` - 是否显示字数统计

### ✅ 事件支持

- [x] `@update:modelValue` - v-model 更新事件
- [x] `@focus` - 获得焦点事件
- [x] `@blur` - 失去焦点事件
- [x] `@change` - 值变化事件

### ✅ 尺寸规范

- [x] `sm` - height 32px, padding 8px 12px, fontSize 12px
- [x] `md` - height 40px, padding 10px 16px, fontSize 14px (默认)
- [x] `lg` - height 44px, padding 12px 20px, fontSize 14px

### ✅ 状态样式

- [x] `default` - 灰色边框，黑色文字，无图标
- [x] `success` - 绿色边框，绿色勾选图标
- [x] `error` - 红色边框，红色错误图标
- [x] `warning` - 黄色边框，黄色警告图标
- [x] 错误消息优先于 status (显示红色图标和边框)

### ✅ 功能

- [x] 清除按钮 - 当有内容且 clearable=true 时显示
- [x] 字数统计 - 当 maxlength 设置时显示 "当前/最大"
- [x] 帮助文本 - 灰色，小字体，在输入框下方
- [x] 错误消息 - 红色，紧跟在输入框下方，优先于帮助文本
- [x] 前置图标 - 自动根据状态显示相应图标，或显示自定义图标
- [x] 焦点样式 - 获得焦点时显示蓝色边框和阴影

### ✅ 输入验证

- [x] type="number" 时过滤非数字输入 (支持负号和小数点)
- [x] maxlength 自动截断超长输入
- [x] 其他类型不强制验证，留给应用层处理

### ✅ 无障碍支持

- [x] label 通过 :for 正确关联输入框
- [x] 清除按钮带有 aria-label
- [x] 使用语义化的 HTML 标签

### ✅ 样式响应式

- [x] 宽度 100% 适应容器
- [x] 所有尺寸在移动端正常显示
- [x] 过渡效果流畅 (使用 var(--transition-base))

### ✅ TypeScript 完整

- [x] 所有 Props 有完整的类型定义
- [x] 所有 Emits 有完整的类型定义
- [x] 类型别名清晰 (InputType, InputSize, InputStatus)
- [x] 接口清晰 (Props, Emits)

---

## 实现细节

### 样式架构

```
.adm-input-wrapper                    // 最外层容器
├── .adm-input__label                // 标签
├── .adm-input__container            // 输入框容器 (Flex)
│   ├── .adm-input__prefix           // 前置图标
│   ├── .adm-input__field            // 输入框本体
│   └── .adm-input__actions          // 后置操作区
│       ├── .adm-input__char-count   // 字数统计
│       ├── .adm-input__clear-btn    // 清除按钮
│       └── .adm-input__suffix       // 自定义后置内容
├── .adm-input__error                // 错误消息
└── .adm-input__helper               // 帮助文本
```

### 状态类名

```
.adm-input__container--sm             // 小尺寸
.adm-input__container--md             // 中尺寸 (默认)
.adm-input__container--lg             // 大尺寸

.adm-input__container--default        // 默认状态
.adm-input__container--success        // 成功状态
.adm-input__container--error          // 错误状态
.adm-input__container--warning        // 警告状态

.adm-input__container--disabled       // 禁用状态
.adm-input__container--focused        // 焦点状态
```

### 图标管理

使用 @ant-design/icons-vue 提供的图标：

- 成功状态: `CheckCircleOutlined` (✓ 图标)
- 错误状态: `CloseCircleOutlined` (✗ 图标)
- 警告状态: `ExclamationCircleOutlined` (⚠ 图标)

### 输入处理

- `handleInput()` - 处理 input 事件，包括长度限制和类型验证
- `handleFocus()` - 处理焦点事件，更新焦点状态
- `handleBlur()` - 处理失焦事件，清除焦点状态
- `handleClear()` - 清除按钮点击事件

---

## 使用示例

### 基础使用

```vue
<template>
  <Input v-model="username" placeholder="输入用户名" />
</template>

<script setup>
import { ref } from 'vue'
import Input from '@/components/_base/Input.vue'

const username = ref('')
</script>
```

### 带验证和错误提示

```vue
<template>
  <Input
    v-model="email"
    type="email"
    label="邮箱地址"
    placeholder="your@email.com"
    :required="true"
    helperText="我们不会分享你的邮箱"
    :errorMessage="emailError"
  />
</template>

<script setup>
import { computed, ref } from 'vue'
import Input from '@/components/_base/Input.vue'

const email = ref('')
const emailError = computed(() => {
  if (!email.value) return ''
  if (!email.value.includes('@')) return '请输入有效的邮箱地址'
  return ''
})
</script>
```

### 可清除的输入框

```vue
<template>
  <Input
    v-model="bio"
    label="个人简介"
    :maxlength="100"
    :clearable="true"
  />
</template>

<script setup>
import { ref } from 'vue'
import Input from '@/components/_base/Input.vue'

const bio = ref('')
</script>
```

### 不同尺寸

```vue
<template>
  <div>
    <Input size="sm" placeholder="小尺寸" />
    <Input size="md" placeholder="中尺寸" />
    <Input size="lg" placeholder="大尺寸" />
  </div>
</template>
```

### 不同状态

```vue
<template>
  <div>
    <Input status="default" placeholder="默认" />
    <Input status="success" value="✓ 验证成功" :readonly="true" />
    <Input status="warning" placeholder="需要注意" />
    <Input status="error" errorMessage="输入有误" />
  </div>
</template>
```

---

## 样式变量依赖

组件使用以下 CSS 变量（需在主题中定义）：

### 颜色变量

- `--color-text` - 主文字色
- `--color-text-secondary` - 次文字色
- `--color-text-tertiary` - 第三级文字色（浅灰）
- `--color-text-disabled` - 禁用文字色
- `--color-border` - 边框色
- `--color-border-dark` - 深边框色
- `--color-border-light` - 浅边框色
- `--color-bg` - 背景色
- `--color-bg-secondary` - 次背景色
- `--color-bg-disabled` - 禁用背景色
- `--color-primary` - 主色（通常蓝色）
- `--color-success` - 成功色（绿色）
- `--color-danger` - 错误色（红色）
- `--color-warning` - 警告色（黄色）

### 间距变量

- `--spacing-1` - 4px
- `--spacing-2` - 8px
- `--spacing-3` - 12px
- `--spacing-4` - 16px
- `--spacing-5` - 20px
- `--spacing-6` - 24px

### 字体变量

- `--font-family-base` - 基础字体族
- `--font-family-mono` - 等宽字体族
- `--font-size-body-sm` - 12px
- `--font-size-body-md` - 14px
- `--font-size-caption` - 12px（标题）

### 其他变量

- `--radius-lg` - 大圆角（8px）
- `--radius-md` - 中圆角（6px）
- `--transition-base` - 基础过渡（200ms ease）

---

## 已知限制

1. **不支持自定义清除按钮** - 清除按钮样式固定为 "×"
2. **maxlength 软限制** - 依赖原生 input 的 maxlength 属性
3. **number 类型验证简单** - 仅检查格式，不检查数值范围

---

## 后续改进方向

- [ ] 支持自定义清除按钮图标
- [ ] 支持前缀/后缀文本
- [ ] 支持密码可见性切换
- [ ] 支持加载状态
- [ ] 支持更多输入类型 (search, date, time 等)
- [ ] 支持自动完成列表
- [ ] 添加单元测试

---

## 相关文件

- `Input.vue` - 组件源代码
- `Input.demo.vue` - 完整演示和使用示例
- Button.vue - 参考的另一个基础组件
- Card.vue - 参考的另一个基础组件

---

## 提交信息

```
feat(components): 升级 Input 组件到 v1.1.0

- 新增 status 状态支持 (success | error | warning)
- 新增 clearable 清除按钮功能
- 新增 size 尺寸变体 (sm | md | lg)
- 新增 maxlength 和字数统计
- 新增 icon 前置图标支持
- 新增 readonly 只读状态
- 改进焦点状态样式
- 改进错误状态样式优先级
- 完善 TypeScript 类型定义
- 添加完整演示文件

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```
