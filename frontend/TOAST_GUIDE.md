# Toast 通知组件使用指南

## 概述

Toast 是全局通知组件，用于向用户显示临时消息提示。支持 5 种类型（成功、错误、警告、信息、加载）、3 种位置、自定义时长，并支持队列管理（最多同时显示 3 个）。

## 组件位置

- **组件**：`src/components/Toast.vue`
- **工具函数**：`src/utils/toast.ts`
- **测试页面**：`src/pages/test-toast/test-toast.vue`

## 快速开始

### 1. 在 App.vue 中初始化（已完成）

```vue
<script setup lang="ts">
import Toast from '@/components/Toast.vue'
import { initToast } from '@/utils/toast'
import { ref, onMounted } from 'vue'

const toastRef = ref()

onMounted(() => {
  if (toastRef.value) {
    initToast(toastRef.value)
  }
})
</script>

<template>
  <Toast ref="toastRef" />
  <!-- 其他内容 -->
</template>
```

### 2. 在组件中使用

```vue
<script setup lang="ts">
import { successToast, errorToast, showToast } from '@/utils/toast'

function handleSave() {
  // 成功通知
  successToast('保存成功！')
}

function handleError() {
  // 错误通知
  errorToast('网络连接失败')
}

function handleCustom() {
  // 自定义通知
  showToast('正在处理...', { 
    type: 'loading', 
    duration: 0,  // 不自动关闭
    position: 'center'
  })
}
</script>
```

## API 文档

### 便捷函数

#### `successToast(message: string, duration?: number): string`

显示成功通知（绿色，默认 1.5 秒后关闭）

```typescript
successToast('保存成功')
successToast('上传完成', 2000)  // 自定义时长 2 秒
```

#### `errorToast(message: string, duration?: number): string`

显示错误通知（红色，默认 2 秒后关闭）

```typescript
errorToast('操作失败')
errorToast('网络错误，请重试', 2500)
```

#### `warningToast(message: string, duration?: number): string`

显示警告通知（橙色，默认 2 秒后关闭）

```typescript
warningToast('请确认删除')
warningToast('网络较慢', 3000)
```

#### `infoToast(message: string, duration?: number): string`

显示信息通知（蓝色，默认 1.5 秒后关闭）

```typescript
infoToast('已收到您的反馈')
infoToast('更新完成', 2000)
```

#### `loadingToast(message: string): string`

显示加载通知（暗色，持续显示，需手动关闭）

```typescript
const toastId = loadingToast('加载中...')

// 做一些事情...

removeToast(toastId)  // 关闭通知
```

### 高级函数

#### `showToast(message: string, options?: ToastOptions): string`

显示自定义通知，返回 Toast ID

```typescript
const id = showToast('Processing...', {
  type: 'loading',        // 类型：success | error | warning | info | loading
  duration: 0,            // 时长（毫秒），0 表示不自动关闭
  position: 'center'      // 位置：top | center | bottom
})
```

#### `removeToast(id: string): void`

手动移除指定通知

```typescript
const id = loadingToast('Processing...')
// 3 秒后关闭
setTimeout(() => removeToast(id), 3000)
```

#### `clearToasts(): void`

清除所有通知

```typescript
clearToasts()
```

## 类型定义

```typescript
export type ToastType = 'success' | 'error' | 'warning' | 'info' | 'loading'
export type ToastPosition = 'top' | 'center' | 'bottom'

export interface ToastOptions {
  type?: ToastType              // 通知类型，默认 'info'
  duration?: number             // 显示时长（毫秒），默认 1500
  position?: ToastPosition      // 显示位置，默认 'center'
}
```

## 功能特性

### ✅ 已实现

- [x] 5 种通知类型（成功、错误、警告、信息、加载）
- [x] 每种类型的专属颜色和图标
- [x] 3 种位置选项（顶部、中间、底部）
- [x] 自动关闭（可配置时长）
- [x] 手动关闭支持
- [x] 加载状态旋转动画
- [x] 队列管理（最多 3 个同时显示）
- [x] 进度条动画
- [x] 淡入淡出过渡效果
- [x] 完整的 TypeScript 类型定义

### 样式细节

| 属性 | 值 |
|------|-----|
| 背景色 | 根据类型不同（成功：绿色，错误：红色，警告：橙色，信息：蓝色，加载：深灰） |
| 文字颜色 | 白色 |
| 字体大小 | 14px |
| 圆角 | 6px |
| Z-index | 9999 |
| 最大宽度 | 90% |
| 位置：顶部 | 距顶部 40px |
| 位置：中间 | 屏幕竖向中心 |
| 位置：底部 | 距底部 20% |

## 实际使用示例

### 表单提交

```typescript
async function submitForm() {
  try {
    loadingToast('保存中...')
    const response = await api.post('/save', data)
    
    if (response.success) {
      successToast('保存成功！')
    } else {
      errorToast('保存失败，请重试')
    }
  } catch (error) {
    errorToast('网络错误，请检查连接')
  }
}
```

### 文件上传

```typescript
async function uploadFile(file: File) {
  const id = loadingToast('上传中...')
  
  try {
    await api.upload(file)
    removeToast(id)
    successToast('上传成功', 1500)
  } catch (error) {
    removeToast(id)
    errorToast('上传失败，请重试', 2000)
  }
}
```

### 确认删除

```typescript
function deleteItem(id: string) {
  warningToast('项目已删除', 1500)
  // 执行删除操作...
}
```

## 测试

访问 `/pages/test-toast/test-toast.vue` 页面可以测试所有 Toast 功能：

1. 基础类型测试（5 种类型）
2. 加载状态测试
3. 位置测试（顶部、中间、底部）
4. 队列管理测试（显示 5 个通知，验证只显示 3 个）
5. 自定义时长测试
6. 操作日志追踪

## 注意事项

1. **初始化必须**：必须在 App.vue 的 onMounted 中调用 initToast，否则工具函数无法使用
2. **队列限制**：同时最多显示 3 个 Toast，新增时会移除最早的一个
3. **手动释放**：加载通知需要手动调用 removeToast() 关闭
4. **时长为 0**：duration 为 0 时表示不自动关闭，需要手动关闭或清除
5. **点击关闭**：用户可以点击 Toast 直接关闭

## 常见问题

**Q：Toast 没有显示？**
A：检查是否在 App.vue 中调用了 initToast() 函数。

**Q：如何阻止 Toast 自动关闭？**
A：设置 `duration: 0`，然后使用 removeToast() 手动关闭。

**Q：能否同时显示超过 3 个 Toast？**
A：不能，系统会自动限制为 3 个，新增时会移除最早的通知。

**Q：如何修改 Toast 的样式？**
A：编辑 `src/components/Toast.vue` 中的 `<style>` 部分。
