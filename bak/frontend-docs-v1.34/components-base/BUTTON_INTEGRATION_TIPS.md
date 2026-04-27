# Button 组件 - 项目集成提示

> 本文档帮助团队快速集成 Button 组件到项目中

---

## 🎯 3 分钟快速开始

### 1️⃣ 导入组件
```typescript
import Button from '@/components/_base/Button.vue'
```

### 2️⃣ 在模板中使用
```vue
<Button variant="primary" @click="handleSubmit">
  提交
</Button>
```

### 3️⃣ 完成!
就这么简单 ✨

---

## 📖 完整文档位置

| 需求 | 文档 |
|------|------|
| ⚡ 速查表 | `BUTTON_QUICK_REFERENCE.md` |
| 📖 完整指南 | `BUTTON_INTEGRATION_GUIDE.md` |
| ✅ 验证清单 | `Button.verification.md` |
| 📋 完成总结 | `BUTTON_COMPLETION_SUMMARY.md` |
| 🎨 演示页面 | `Button.demo.vue` |

---

## 🚀 常见集成场景

### 场景 1: 简单按钮
```vue
<Button @click="handleClick">点击</Button>
```

### 场景 2: 表单提交
```vue
<form @submit.prevent="handleSubmit">
  <Button type="submit" :loading="isLoading">
    提交
  </Button>
</form>
```

### 场景 3: 删除操作
```vue
<Button 
  variant="danger" 
  :loading="isDeleting"
  @click="handleDelete"
>
  删除
</Button>
```

### 场景 4: 按钮组
```vue
<div class="button-group">
  <Button variant="ghost" @click="cancel">取消</Button>
  <Button variant="primary" @click="confirm">确认</Button>
</div>
```

### 场景 5: 响应式布局
```vue
<Button block variant="secondary">
  全宽按钮 (移动设备优先)
</Button>
```

---

## 🔧 常用 Props 组合

### 主操作按钮
```vue
<Button variant="primary" size="md">
  主操作
</Button>
```

### 次操作按钮
```vue
<Button variant="secondary">
  次操作
</Button>
```

### 工具栏按钮
```vue
<Button variant="ghost" size="sm">
  选项
</Button>
```

### 危险操作
```vue
<Button variant="danger" @click="confirmDelete">
  删除
</Button>
```

### 异步操作
```vue
<Button :loading="isPending" @click="asyncAction">
  保存
</Button>
```

---

## ⚙️ Props 全参考

```typescript
interface Props {
  // 样式变体: 'primary' | 'secondary' | 'ghost' | 'danger'
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  
  // 尺寸: 'sm' (32px) | 'md' (40px) | 'lg' (44px)
  size?: 'lg' | 'md' | 'sm';
  
  // HTML button type
  type?: 'button' | 'submit' | 'reset';
  
  // 按钮文字 (建议用 slot 代替)
  label?: string;
  
  // 禁用状态
  disabled?: boolean;
  
  // 加载状态 (显示旋转动画, 禁用点击)
  loading?: boolean;
  
  // 全宽模式 (width: 100%)
  block?: boolean;
  
  // 前置图标 (预留接口)
  icon?: any;
}
```

---

## 🎨 Variant 选择流程图

```
需要什么操作?
│
├─ 主要操作
│  └─ 用 primary (蓝色)
│
├─ 次要操作
│  └─ 用 secondary (浅蓝)
│
├─ 工具/轻量操作
│  └─ 用 ghost (透明)
│
└─ 删除/危险操作
   └─ 用 danger (红色)
```

---

## 📱 Size 选择流程图

```
界面类型?
│
├─ 移动设备
│  └─ 优先用 lg 或 md
│
├─ 桌面应用
│  ├─ 工具栏/密集 → sm
│  ├─ 普通 → md (推荐)
│  └─ 主操作/大屏 → lg
│
└─ 响应式
   └─ md (默认) 可自动调整
```

---

## 💡 TypeScript 用法

### 定义组件引用
```typescript
import Button from '@/components/_base/Button.vue'
import { ref } from 'vue'

const submitBtn = ref<InstanceType<typeof Button>>()

// 访问组件实例
submitBtn.value?.$el.focus()
```

### 定义 Click 事件处理
```typescript
const handleClick = (e: MouseEvent) => {
  console.log('被点击:', e)
}
```

---

## 🔄 与其他组件搭配

### 搭配 Form
```vue
<form @submit.prevent="handleSubmit">
  <input v-model="formData" />
  <Button type="submit" :loading="isSubmitting">
    提交
  </Button>
</form>
```

### 搭配 Modal
```vue
<Modal v-if="showModal">
  <p>确认删除?</p>
  <template #footer>
    <Button variant="ghost" @click="cancel">取消</Button>
    <Button variant="danger" @click="confirm">删除</Button>
  </template>
</Modal>
```

### 搭配 List
```vue
<div v-for="item in items" class="list-item">
  {{ item.name }}
  <Button variant="ghost" size="sm" @click="edit(item)">
    编辑
  </Button>
</div>
```

---

## ⚠️ 常见错误

### ❌ 错误 1: 忘记导入
```vue
<!-- ❌ 错误 -->
<Button>点击</Button>  <!-- Component not defined -->
```

### ✅ 正确做法
```vue
<!-- ✅ 正确 -->
<script setup>
import Button from '@/components/_base/Button.vue'
</script>
<template>
  <Button>点击</Button>
</template>
```

### ❌ 错误 2: 设置错误的 type
```vue
<!-- ❌ 错误 -->
<Button type="link">  <!-- 不支持 link -->
```

### ✅ 正确做法
```vue
<!-- ✅ 正确 -->
<Button>普通</Button>
<Button type="submit">提交</Button>
<Button variant="ghost">轻量</Button>  <!-- 如果要像链接 -->
```

### ❌ 错误 3: 在禁用状态下仍然显示 loading
```vue
<!-- ❌ 错误 -->
<Button disabled :loading="true">  <!-- 冗余 -->
```

### ✅ 正确做法
```vue
<!-- ✅ 正确 -->
<Button :loading="isLoading">  <!-- loading 自动禁用 -->
```

---

## 🎓 学习路径

### 初学者 (5 分钟)
1. 看 `BUTTON_QUICK_REFERENCE.md`
2. 复制粘贴示例使用

### 进阶 (15 分钟)
1. 浏览 `BUTTON_INTEGRATION_GUIDE.md` 的"常见用法"
2. 在自己的项目中实践
3. 查看 `Button.demo.vue` 演示

### 深入理解 (30 分钟)
1. 阅读 `Button.verification.md` 了解所有功能
2. 查看 `BUTTON_COMPLETION_SUMMARY.md` 了解设计决策
3. 探索 `Button.vue` 源码

---

## 🚨 性能建议

### ✅ 推荐
```vue
<!-- 好: 每个按钮独立 -->
<Button @click="handleA">按钮 A</Button>
<Button @click="handleB">按钮 B</Button>
```

### ✅ 推荐
```vue
<!-- 好: 使用 v-for 生成按钮 -->
<Button 
  v-for="action in actions"
  :key="action.id"
  @click="() => executeAction(action)"
>
  {{ action.label }}
</Button>
```

### ⚠️ 谨慎
```vue
<!-- 可以: 大量按钮时考虑虚拟列表 -->
<VirtualList>
  <Button v-for="item in items">...</Button>
</VirtualList>
```

---

## 📊 样式覆盖

### 不推荐直接修改组件
```css
/* ❌ 不推荐 -->
.adm-button {
  background: red !important;  /* 硬覆盖 */
}
```

### ✅ 推荐通过 CSS 变量
```css
/* ✅ 推荐 */
:root {
  --color-primary: #ff0000;  /* 改变主题色 */
}
```

### ✅ 推荐通过 variant
```vue
<!-- ✅ 推荐 -->
<Button variant="custom">  <!-- 如果需要 custom variant, 在基础上扩展 -->
```

---

## 🐛 调试技巧

### 检查是否正确禁用
```typescript
console.log('Disabled:', button.disabled)
console.log('Aria-disabled:', button.getAttribute('aria-disabled'))
```

### 检查是否正确绑定事件
```typescript
button.addEventListener('click', () => console.log('Clicked!'))
button.click()  // 测试触发
```

### 检查样式是否正确应用
```typescript
console.log('Classes:', button.className)
const styles = getComputedStyle(button)
console.log('Background:', styles.backgroundColor)
```

---

## 📞 获得帮助

1. **快速问题** → 查看 `BUTTON_QUICK_REFERENCE.md`
2. **集成问题** → 查看 `BUTTON_INTEGRATION_GUIDE.md`
3. **验证问题** → 查看 `Button.verification.md`
4. **源码问题** → 查看 `Button.vue`
5. **功能建议** → 查看 `BUTTON_COMPLETION_SUMMARY.md` 的"未来扩展"

---

## ✅ 核检清单 (集成前)

- [ ] 我已导入 Button 组件
- [ ] 我已选择合适的 variant
- [ ] 我已选择合适的 size
- [ ] 我已处理 @click 事件
- [ ] 我已测试禁用状态
- [ ] 我已测试 loading 状态
- [ ] 我已测试响应式效果

---

**准备好了? 开始使用 Button 组件吧! 🚀**
