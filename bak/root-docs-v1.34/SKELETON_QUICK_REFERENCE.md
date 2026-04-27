## Skeleton 骨架屏组件 - 快速参考

### 📍 文件位置

```
frontend/src/components/Skeleton.vue          # 主组件
frontend/src/components/Skeleton.demo.vue     # 演示文件
frontend/src/components/Skeleton.verification.md  # 完整文档
```

### 🎯 快速使用

```vue
<!-- 单行文本 -->
<Skeleton shape="line" width="100%" height="16px" />

<!-- 多行段落 -->
<Skeleton shape="line" count="3" gap="8px" />

<!-- 头像圆形 -->
<Skeleton shape="circle" width="48px" height="48px" />

<!-- 图片矩形 -->
<Skeleton shape="rect" width="100%" height="200px" />

<!-- 按钮 -->
<Skeleton shape="button" width="120px" height="40px" />

<!-- 禁用动画 -->
<Skeleton shape="line" :animated="false" />
```

### 📋 Props 列表

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `shape` | `'line' \| 'circle' \| 'rect' \| 'button'` | `'line'` | 骨架形状 |
| `width` | `number \| string` | `'100%'` | 宽度（支持 px, %, em）|
| `height` | `number \| string` | `'16px'` | 高度（circle 自动等于 width）|
| `count` | `number` | `1` | 行数（多行渲染）|
| `gap` | `string` | `'8px'` | 行间距 |
| `animated` | `boolean` | `true` | 是否显示动画 |

### 🎨 样式特性

✅ **主题支持**
- 使用 CSS 变量：`--color-bg-tertiary`
- 支持亮暗模式自动切换
- 支持高对比度模式
- Fallback 颜色：`#f5f5f5`

✅ **动画**
- 脉冲效果：opacity 0.4 → 1.0 → 0.4
- 持续时间：1.5 秒
- 缓动函数：ease-in-out
- 支持 `prefers-reduced-motion`

✅ **圆角**
- `line/rect`：`--border-radius-md` (6px)
- `circle`：50% (完全圆形)
- `button`：`--border-radius-lg` (8px)

### 💻 TypeScript

```typescript
type SkeletonShape = 'line' | 'circle' | 'rect' | 'button'

interface Props {
  shape?: SkeletonShape
  width?: number | string
  height?: number | string
  count?: number
  gap?: string
  animated?: boolean
  class?: string
}
```

### 🔧 实际例子

**加载卡片**
```vue
<div style="display: flex; gap: 12px">
  <!-- 头像 -->
  <Skeleton shape="circle" width="64px" height="64px" />
  
  <!-- 内容 -->
  <div style="flex: 1">
    <Skeleton shape="line" width="80%" height="16px" />
    <Skeleton shape="line" count="2" gap="6px" width="100%" height="12px" style="margin-top: 8px" />
  </div>
</div>
```

**加载列表项**
```vue
<div v-for="i in 3" :key="i" style="padding: 12px 0; border-bottom: 1px solid #e5e5e5">
  <div style="display: flex; gap: 12px">
    <Skeleton shape="rect" width="80px" height="80px" />
    <div style="flex: 1">
      <Skeleton shape="line" width="60%" height="16px" />
      <Skeleton shape="line" count="2" gap="6px" width="100%" height="12px" style="margin-top: 6px" />
    </div>
  </div>
</div>
```

### ✨ 特点

- ✅ Vue 3 + TypeScript
- ✅ 零依赖
- ✅ CSS 变量支持
- ✅ 响应式设计
- ✅ 无障碍支持（`prefers-reduced-motion`）
- ✅ 暗黑模式支持
- ✅ 完整的 JSDoc 文档
- ✅ 生产就绪

### 📦 导入

```vue
<script setup lang="ts">
import Skeleton from '@/components/Skeleton.vue'
</script>
```

### 🧪 验证

运行类型检查：
```bash
cd frontend
npm run type-check
```

### 📝 注意事项

1. **circle 形状**：高度自动等于宽度，形成正圆
2. **count 参数**：当 count > 1 时使用 flex 列布局
3. **动画性能**：使用 CSS 动画而非 JavaScript，性能最优
4. **主题变量**：自动跟随系统主题（亮/暗模式）
5. **打印模式**：动画会自动禁用以优化打印效果

### 🚀 下一步

1. 在实际应用中集成使用
2. 可选：配合 `v-if="loading"` 控制加载状态
3. 可选：创建预设组件（如 `SkeletonCard`、`SkeletonList`）
4. 可选：集成加载状态管理库

---

**版本**: 1.0.0  
**状态**: ✅ 生产就绪  
**最后更新**: 2024/01/20
