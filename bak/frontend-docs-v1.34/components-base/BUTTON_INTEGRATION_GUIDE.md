# Button 组件集成指南

## 快速开始

### 1. 导入组件
```vue
<script setup lang="ts">
import Button from '@/components/_base/Button.vue'
</script>

<template>
  <Button variant="primary">点击我</Button>
</template>
```

### 2. 基础用法
```vue
<!-- 默认 (primary, md) -->
<Button>默认按钮</Button>

<!-- 自定义 variant -->
<Button variant="secondary">次按钮</Button>
<Button variant="ghost">幽灵按钮</Button>
<Button variant="danger">危险按钮</Button>

<!-- 自定义 size -->
<Button size="sm">小</Button>
<Button size="md">中 (默认)</Button>
<Button size="lg">大</Button>

<!-- 全宽 -->
<Button block>全宽按钮</Button>

<!-- 禁用 -->
<Button disabled>禁用</Button>

<!-- 加载态 -->
<Button :loading="isLoading">保存中</Button>

<!-- 事件处理 -->
<Button @click="handleClick">点击</Button>
```

## Props 详解

| Prop | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `variant` | `'primary' \| 'secondary' \| 'ghost' \| 'danger'` | `'primary'` | 按钮变体 |
| `size` | `'sm' \| 'md' \| 'lg'` | `'md'` | 按钮尺寸 |
| `type` | `'button' \| 'submit' \| 'reset'` | `'button'` | HTML button 类型 |
| `disabled` | `boolean` | `false` | 是否禁用 |
| `loading` | `boolean` | `false` | 是否加载中 |
| `block` | `boolean` | `false` | 是否全宽 |
| `label` | `string` | `''` | 按钮文字 (不推荐用，建议用 slot) |
| `icon` | `VNode` | `undefined` | 前置图标 (预留接口) |

## Events

| Event | 参数 | 说明 |
|-------|------|------|
| `@click` | `MouseEvent` | 点击事件 (禁用/加载中不触发) |

## Variant 选择指南

| Variant | 使用场景 | 示例 |
|---------|---------|------|
| **primary** | 主行动按钮，强调用户应该执行的最重要操作 | 提交表单、创建新项、保存 |
| **secondary** | 次要操作，支持主操作但不是重点 | 下一步、更多选项、预览 |
| **ghost** | 轻量级操作，用于工具栏或菜单 | 复制、关闭、取消、帮助 |
| **danger** | 危险或破坏性操作，需要用户谨慎 | 删除、清空、清除历史 |

## Size 尺寸对照表

| Size | Height | Padding | Font Size | 使用场景 |
|------|--------|---------|-----------|---------|
| **sm** | 32px | 8px 12px | 12px | 密集型列表、工具栏、紧凑界面 |
| **md** | 40px | 10px 16px | 14px | 默认选择，适用于大多数场景 |
| **lg** | 44px | 12px 20px | 14px | 页面主操作、移动设备 |

## 常见用法

### 表单提交
```vue
<script setup lang="ts">
import { ref } from 'vue'
import Button from '@/components/_base/Button.vue'

const isSubmitting = ref(false)

const handleSubmit = async () => {
  isSubmitting.value = true
  try {
    await submitForm()
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <form @submit.prevent="handleSubmit">
    <input v-model="formData.name" type="text" />
    <Button type="submit" :loading="isSubmitting">
      {{ isSubmitting ? '提交中' : '提交' }}
    </Button>
  </form>
</template>
```

### 确认删除
```vue
<template>
  <div>
    <Button variant="danger" @click="showDeleteConfirm">
      删除项目
    </Button>
    
    <Modal v-if="showConfirm" title="确认删除?">
      <p>此操作无法撤销</p>
      <div class="modal-footer">
        <Button variant="ghost" @click="showConfirm = false">
          取消
        </Button>
        <Button 
          variant="danger" 
          :loading="isDeleting"
          @click="handleDelete"
        >
          确认删除
        </Button>
      </div>
    </Modal>
  </div>
</template>
```

### 按钮组
```vue
<template>
  <div class="button-group">
    <Button variant="ghost" @click="handlePrev">上一步</Button>
    <Button variant="primary" @click="handleNext">下一步</Button>
  </div>
</template>

<style scoped>
.button-group {
  display: flex;
  gap: 12px;
}
</style>
```

### 响应式按钮栏
```vue
<template>
  <div class="button-bar">
    <Button block variant="primary" @click="handleSave">
      保存
    </Button>
    <Button block variant="ghost" @click="handleCancel">
      取消
    </Button>
  </div>
</template>

<style scoped>
.button-bar {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

@media (min-width: 600px) {
  .button-bar {
    flex-direction: row;
  }
}
</style>
```

## 样式定制

### 使用 CSS 变量
Button 组件依赖以下 CSS 变量，可在 `theme/variables.css` 中自定义：

```css
/* 颜色 */
--color-primary: #1890ff;
--color-primary-active: #096dd9;
--color-danger: #ff4d4f;
--color-neutral-0: #ffffff;

/* 排版 */
--font-family-base: system fonts;
--font-weight-medium: 500;

/* 间距 & 圆角 */
--radius-lg: 8px;

/* 动画 */
--transition-base: 0.3s;
```

### 全局样式覆盖 (不推荐)
如果需要修改所有 Button 的样式，可在 `styles/global.css` 中添加：

```css
.adm-button--primary {
  /* 自定义样式 */
}
```

## 无障碍支持

Button 组件已实现以下无障碍特性：
- ✅ 正确的语义 HTML (`<button>`)
- ✅ `aria-disabled` 属性
- ✅ Focus-visible 焦点指示器
- ✅ 颜色对比度符合 WCAG AA
- ✅ 支持 `prefers-reduced-motion`
- ✅ 支持 `prefers-contrast`

### 键盘导航
- `Tab`: 获得焦点
- `Space` / `Enter`: 激活按钮
- `Shift+Tab`: 反向焦点

## 性能优化

Button 组件已优化以下性能指标：
- ✅ 使用 CSS `transform` 和 `border` 实现动画 (不触发 layout)
- ✅ 使用 CSS 变量避免重复编译 (支持运行时主题切换)
- ✅ 最小化组件大小 (< 1KB gzipped)
- ✅ 支持树摇除 (tree-shaking)

## 浏览器兼容性

| 浏览器 | 版本 | 支持 |
|--------|------|------|
| Chrome | 88+ | ✅ |
| Edge | 88+ | ✅ |
| Firefox | 85+ | ✅ |
| Safari | 14+ | ✅ |
| iOS Safari | 14+ | ✅ |
| Android Chrome | 88+ | ✅ |

## 常见问题

### Q: 如何添加 icon?
A: 在 slot 中手动传入:
```vue
<Button>
  <SaveIcon /> 保存
</Button>
```

### Q: 如何自定义加载文本?
A: 目前加载时显示固定文本 "Loading..."，后续版本可能添加 `loadingText` prop。

### Q: 如何禁用但保留焦点?
A: 这违反了无障碍标准。应改为使用 `type="button"` + 手动检查逻辑。

### Q: 如何在加载中显示进度?
A: Button 暂不支持进度显示，可考虑配合进度条组件。

### Q: 如何制作 icon 按钮?
A: 在 slot 中仅放入 icon，不放文字:
```vue
<Button size="sm" variant="ghost">
  <CloseIcon />
</Button>
```

## 相关组件

- **Input**: 输入框组件
- **Card**: 卡片容器
- **Modal**: 弹窗组件 (通常包含确认/取消按钮)

## 版本历史

### v1.0.0 (2024/01/20)
- ✨ 初始发布
- 🎨 4 个 variant (primary, secondary, ghost, danger)
- 📏 3 个 size (sm, md, lg)
- ⚙️ 支持 loading, disabled, block, type props
- ♿ 无障碍支持 (WCAG AA)
- 📱 响应式设计
- 🎬 流畅动画 (支持 prefers-reduced-motion)

## 更新日志

查看 `CHANGELOG` 文件了解详细变更记录。

---

**需要帮助?** 查看 `Button.verification.md` 了解验证清单和测试指导。
