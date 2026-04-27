# ErrorBoundary 组件验证清单

## 功能验证

### ✅ 1. 基础功能
- [x] 组件能正确捕获子组件的 JS 错误
- [x] 错误时显示友好的错误页面
- [x] 提供"重试"按钮（重置错误状态）
- [x] 提供"返回首页"按钮（导航到首页）

### ✅ 2. Props 实现
- [x] `title`: 自定义错误标题 (默认: 'Something went wrong')
- [x] `message`: 自定义错误详情（可选，优先于捕获的错误消息）
- [x] `showDetails`: 控制是否显示错误堆栈 (默认: false)
- [x] 支持传入自定义 fallback slot

### ✅ 3. Slot 支持
- [x] 默认 slot：包含正常内容
- [x] fallback slot：自定义错误 UI（可选）
  - 接收 `error` 和 `retry` 参数

### ✅ 4. 事件支持
- [x] `@error` 事件：捕获到错误时触发，传递 Error 对象

### ✅ 5. 实现细节
- [x] 使用 Vue 3 的 `onErrorCaptured` hook
- [x] 错误状态独立管理
- [x] 完整的 TypeScript 支持
- [x] 样式使用 rpx 单位（移动端适配）
- [x] 错误堆栈仅在 showDetails=true 时显示

### ✅ 6. 样式特性
- [x] 全屏覆盖（min-height: 100vh）
- [x] 卡片模式设计
- [x] 中性配色（蓝色主色 #4361ee，灰色辅助）
- [x] 响应式按钮设计
- [x] 错误堆栈可滚动 (max-height: 200rpx)

## 使用示例

### 基础用法
```vue
<template>
  <ErrorBoundary>
    <MyComponent />
  </ErrorBoundary>
</template>
```

### 自定义配置
```vue
<template>
  <ErrorBoundary
    title="页面加载失败"
    message="请检查网络连接"
    :showDetails="isDev"
    @error="handleError"
  >
    <MyComponent />
  </ErrorBoundary>
</template>

<script setup lang="ts">
const isDev = import.meta.env.DEV

function handleError(error: Error) {
  console.error('页面错误:', error)
  // 可以上报到错误追踪系统
}
</script>
```

### 自定义 Fallback UI
```vue
<template>
  <ErrorBoundary @error="handleError">
    <template #fallback="{ error, retry }">
      <div class="custom-error">
        <h2>发生错误</h2>
        <p>{{ error.message }}</p>
        <button @click="retry">重试</button>
      </div>
    </template>
    
    <MyComponent />
  </ErrorBoundary>
</template>
```

## 实现详情

### 组件 API

#### Props
| 属性 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `title` | string | 'Something went wrong' | 错误页面标题 |
| `message` | string | '' | 自定义错误消息（可选） |
| `showDetails` | boolean | false | 是否显示错误堆栈 |

#### Emits
| 事件 | 参数 | 说明 |
|------|------|------|
| `error` | `error: Error` | 捕获到错误时触发 |

#### Slots
| 插槽名 | 说明 | 作用域 |
|--------|------|--------|
| `default` | 正常内容 | - |
| `fallback` | 自定义错误 UI | `{ error: Error, retry: () => void }` |

### 错误捕获流程
1. 子组件抛出错误
2. `onErrorCaptured` hook 拦截错误
3. 设置 error 状态，更新 errorMessage 和 errorDetail
4. 触发 `@error` 事件
5. 显示错误 UI（或 fallback slot）
6. 用户点击"重试"清空错误状态，重新渲染子组件

### 特殊说明

- **错误处理**: 返回 `false` 阻止错误冒泡到父组件
- **重试机制**: 通过清空 error state 实现（自动重新渲染子组件）
- **导航**: "返回首页"使用 `uni.reLaunch()` 刷新应用
- **生产环境**: 建议 showDetails=false，防止暴露错误堆栈

## 编译验证

✅ TypeScript 编译无错误
✅ 符合 Vue 3 Composition API 规范
✅ 完整的类型注解

---

**交付日期**: 2025-04-27
**组件版本**: 1.0.0
