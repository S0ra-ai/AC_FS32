<!-- Button 组件使用快速参考 -->

## 导入

```typescript
import Button from '@/components/_base/Button.vue'
```

## 最简单的用法

```vue
<Button>点击</Button>
```

## 所有 Props

```vue
<Button
  variant="primary"  <!-- 'primary' | 'secondary' | 'ghost' | 'danger' -->
  size="md"          <!-- 'sm' | 'md' | 'lg' -->
  type="button"      <!-- 'button' | 'submit' | 'reset' -->
  :disabled="false"
  :loading="false"
  :block="false"
  label="按钮"
  @click="handleClick"
>
  可选的 slot 内容
</Button>
```

## Variant 速查

```vue
<Button variant="primary">主按钮 (蓝)</Button>
<Button variant="secondary">次按钮 (浅蓝)</Button>
<Button variant="ghost">幽灵按钮 (透明)</Button>
<Button variant="danger">危险按钮 (红)</Button>
```

## Size 速查

```vue
<Button size="sm">小 (32px)</Button>
<Button size="md">中 (40px, 默认)</Button>
<Button size="lg">大 (44px)</Button>
```

## 常见模式

### 加载按钮
```vue
<Button :loading="isLoading" @click="submit">
  {{ isLoading ? '提交中' : '提交' }}
</Button>
```

### 禁用按钮
```vue
<Button disabled>不可用</Button>
```

### 全宽按钮
```vue
<Button block>占满容器宽度</Button>
```

### 表单
```vue
<Button type="submit">提交</Button>
<Button type="reset">重置</Button>
<Button type="button">普通</Button>
```

### 事件处理
```vue
<Button @click="(e) => console.log(e)">
  点击触发 MouseEvent
</Button>
```

---

完整文档: `Button.verification.md` 和 `BUTTON_INTEGRATION_GUIDE.md`
演示页面: `Button.demo.vue`
