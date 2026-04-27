# Card 组件使用指南

## 📌 概述

`Card` 组件是一个灵活的卡片容器组件，提供了统一的样式、阴影、间距、圆角和交互效果。适用于展示内容、数据、或其他需要容器化的界面元素。

## 📍 文件位置

```
frontend/src/components/_base/Card.vue
```

## 🎯 基本用法

### 最简单的卡片

```vue
<template>
  <Card>
    <p>这是卡片内容</p>
  </Card>
</template>

<script setup>
import Card from '@/components/_base/Card.vue';
</script>
```

### 带标题的卡片

```vue
<Card title="卡片标题">
  <p>卡片内容</p>
</Card>
```

## 📋 Props 参考

### `title`

- **类型**: `string`
- **默认值**: `''`
- **说明**: 卡片标题文本

```vue
<Card title="我的标题">内容</Card>
```

### `shadow`

- **类型**: `'none' | 'sm' | 'md' | 'lg'`
- **默认值**: `'md'`
- **说明**: 阴影强度级别

```vue
<!-- 无阴影 -->
<Card shadow="none">内容</Card>

<!-- 小阴影 -->
<Card shadow="sm">内容</Card>

<!-- 中等阴影（默认） -->
<Card shadow="md">内容</Card>

<!-- 大阴影 -->
<Card shadow="lg">内容</Card>
```

### `padding`

- **类型**: `'xs' | 'sm' | 'md' | 'lg' | 'xl'`
- **默认值**: `'md'`
- **说明**: 内部间距大小

| 值  | 像素 | 说明     |
|-----|------|---------|
| xs  | 4px  | 超小    |
| sm  | 8px  | 小      |
| md  | 16px | 中（默认） |
| lg  | 20px | 大      |
| xl  | 24px | 超大    |

```vue
<Card padding="lg">
  <p>宽裕的内间距</p>
</Card>
```

### `corner`

- **类型**: `'round' | 'square'`
- **默认值**: `'round'`
- **说明**: 圆角风格

```vue
<!-- 圆角（默认） -->
<Card corner="round">内容</Card>

<!-- 直角 -->
<Card corner="square">内容</Card>
```

### `clickable`

- **类型**: `boolean`
- **默认值**: `false`
- **说明**: 是否可点击。启用后，悬停时会显示点击效果

```vue
<Card clickable @click="handleClick">
  <p>点击我！</p>
</Card>

<script setup>
const handleClick = () => {
  console.log('卡片被点击了');
};
</script>
```

### `border`

- **类型**: `boolean`
- **默认值**: `false`
- **说明**: 是否显示边框

```vue
<Card border>内容</Card>
```

## 🎨 Slots 参考

### `default`

卡片的主要内容区域

```vue
<Card title="标题">
  <p>这是主内容</p>
  <p>可以包含任何 HTML 和组件</p>
</Card>
```

### `title`

自定义标题区域（覆盖 `title` prop）

```vue
<Card>
  <template #title>
    <div class="custom-title">
      <span>📊 自定义标题</span>
    </div>
  </template>
  <p>内容</p>
</Card>
```

### `action`

标题右侧的操作区域

```vue
<Card title="标题">
  <template #action>
    <button @click="handleAction">操作</button>
  </template>
  <p>内容</p>
</Card>
```

### `footer`

卡片底部区域，通常用于放置操作按钮

```vue
<Card title="确认对话">
  <p>请确认您的操作</p>
  <template #footer>
    <div style="display: flex; gap: 8px;">
      <button @click="handleCancel">取消</button>
      <button @click="handleConfirm">确认</button>
    </div>
  </template>
</Card>
```

## 💡 实际示例

### 用户资料卡片

```vue
<template>
  <Card shadow="md" padding="lg">
    <template #title>
      <div class="profile-title">
        <span>👤 用户资料</span>
      </div>
    </template>
    <template #action>
      <button class="edit-btn" @click="editProfile">编辑</button>
    </template>

    <div class="profile-content">
      <p><strong>姓名:</strong> 张三</p>
      <p><strong>邮箱:</strong> zhangsan@example.com</p>
      <p><strong>电话:</strong> 13800138000</p>
    </div>

    <template #footer>
      <button class="save-btn" @click="saveProfile">保存更改</button>
    </template>
  </Card>
</template>

<script setup>
const editProfile = () => alert('编辑资料');
const saveProfile = () => alert('保存资料');
</script>

<style scoped>
.profile-title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.edit-btn {
  padding: 4px 12px;
  background-color: #f0f0f0;
  border: 1px solid #d9d9d9;
  border-radius: 4px;
  cursor: pointer;
  transition: background-color 0.3s;
}

.edit-btn:hover {
  background-color: #e0e0e0;
}

.profile-content {
  padding: 12px 0;
}

.profile-content p {
  margin: 8px 0;
  color: #666;
}

.save-btn {
  width: 100%;
  padding: 8px;
  background-color: #1890ff;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 600;
  transition: background-color 0.3s;
}

.save-btn:hover {
  background-color: #0050b3;
}
</style>
```

### 产品列表卡片

```vue
<template>
  <div class="product-grid">
    <Card 
      v-for="product in products" 
      :key="product.id"
      clickable 
      shadow="sm"
      @click="selectProduct(product.id)"
    >
      <div class="product-card">
        <img :src="product.image" :alt="product.name" class="product-image" />
        <h4 class="product-name">{{ product.name }}</h4>
        <p class="product-price">¥{{ product.price }}</p>
        <p class="product-desc">{{ product.description }}</p>
      </div>
      <template #footer>
        <button class="add-to-cart" @click.stop="addToCart(product.id)">
          加入购物车
        </button>
      </template>
    </Card>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import Card from '@/components/_base/Card.vue';

const products = ref([
  { id: 1, name: '产品A', price: 99.99, image: '/product-a.jpg', description: '高质量产品' },
  { id: 2, name: '产品B', price: 149.99, image: '/product-b.jpg', description: '热销产品' },
  { id: 3, name: '产品C', price: 79.99, image: '/product-c.jpg', description: '新品上市' },
]);

const selectProduct = (id) => console.log('选中产品:', id);
const addToCart = (id) => alert(`产品 ${id} 已加入购物车`);
</script>

<style scoped>
.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 16px;
  padding: 16px;
}

.product-card {
  text-align: center;
}

.product-image {
  width: 100%;
  height: 200px;
  object-fit: cover;
  margin-bottom: 12px;
  border-radius: 4px;
}

.product-name {
  margin: 8px 0;
  font-size: 16px;
  font-weight: 600;
  color: #262626;
}

.product-price {
  font-size: 20px;
  font-weight: 700;
  color: #ff4d4f;
  margin: 4px 0 8px 0;
}

.product-desc {
  color: #8c8c8c;
  font-size: 12px;
  margin: 8px 0 0 0;
}

.add-to-cart {
  width: 100%;
  padding: 8px;
  background-color: #1890ff;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: 600;
  transition: background-color 0.3s;
}

.add-to-cart:hover {
  background-color: #0050b3;
}

.add-to-cart:active {
  transform: scale(0.98);
}
</style>
```

### 统计数据卡片

```vue
<template>
  <div class="stats-grid">
    <Card shadow="sm" padding="md">
      <template #title>
        <span>📈 总销售额</span>
      </template>
      <div class="stat-content">
        <div class="stat-value">¥125,680.50</div>
        <p class="stat-change">📊 较上月增长 12.5%</p>
      </div>
    </Card>

    <Card shadow="sm" padding="md">
      <template #title>
        <span>👥 活跃用户</span>
      </template>
      <div class="stat-content">
        <div class="stat-value">8,540</div>
        <p class="stat-change">📊 较上月增长 8.2%</p>
      </div>
    </Card>

    <Card shadow="sm" padding="md">
      <template #title>
        <span>📝 订单数</span>
      </template>
      <div class="stat-content">
        <div class="stat-value">2,456</div>
        <p class="stat-change">📊 较上月增长 5.3%</p>
      </div>
    </Card>
  </div>
</template>

<style scoped>
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  padding: 16px;
}

.stat-content {
  text-align: center;
  padding: 12px 0;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #1890ff;
  margin-bottom: 8px;
}

.stat-change {
  font-size: 12px;
  color: #52c41a;
  margin: 0;
}
</style>
```

## 🎓 高级用法

### 组合 Props 和 Slots

```vue
<Card 
  title="高级卡片" 
  shadow="lg" 
  padding="xl" 
  corner="round" 
  border 
  clickable
  @click="handleFullClick"
>
  <template #action>
    <span class="badge">NEW</span>
  </template>

  <p>这是一个展示所有功能的卡片</p>

  <template #footer>
    <button class="primary-btn">查看详情</button>
  </template>
</Card>
```

### 响应式卡片网格

```vue
<template>
  <div class="responsive-grid">
    <Card v-for="item in items" :key="item.id" shadow="md">
      <h3>{{ item.title }}</h3>
      <p>{{ item.content }}</p>
    </Card>
  </div>
</template>

<style scoped>
.responsive-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
  padding: 16px;
}

@media (max-width: 768px) {
  .responsive-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 576px) {
  .responsive-grid {
    grid-template-columns: 1fr;
  }
}
</style>
```

## 🎨 样式定制

### 使用 CSS 变量

Card 组件使用了大量的 CSS 变量，你可以在全局样式中覆盖它们：

```css
/* 自定义卡片颜色 */
:root {
  --color-bg-primary: #f5f5f5;
  --color-border-secondary: #e0e0e0;
  --color-bg-secondary: #fafafa;
  
  /* 自定义阴影 */
  --box-shadow-md: 0 4px 12px rgba(0, 0, 0, 0.1);
  
  /* 自定义间距 */
  --spacing-lg: 20px;
}
```

### 组件级定制

```vue
<style scoped>
:deep(.adm-card) {
  /* 覆盖默认样式 */
  background-color: linear-gradient(to bottom, #f0f0f0, #ffffff);
}

:deep(.adm-card__title) {
  /* 自定义标题样式 */
  font-size: 18px;
  text-transform: uppercase;
}
</style>
```

## 🌙 暗黑模式

Card 组件自动支持暗黑模式。系统会根据用户的操作系统偏好自动调整样式。

```css
@media (prefers-color-scheme: dark) {
  :root {
    --color-bg-primary: #141414;
    --color-text-primary: #f5f5f5;
  }
}
```

## ♿ 可访问性

Card 组件遵循 WCAG 标准：

- ✅ 使用语义 HTML（`<h3>` 用于标题）
- ✅ 充足的颜色对比度
- ✅ 支持键盘导航（当 `clickable=true` 时）
- ✅ 支持屏幕阅读器

## 📱 响应式设计

Card 组件在所有屏幕尺寸上都能正常工作：

- **移动端** (<576px): 标题竖排布局，操作按钮右对齐
- **平板** (576px-992px): 标题横排布局
- **桌面** (>992px): 完整布局

## 🔗 相关组件

- [Button](/docs/components/button) - 按钮组件
- [Input](/docs/components/input) - 输入框组件

## 📞 常见问题

### Q: 如何在 clickable 卡片中使用按钮而不触发外层点击？

**A**: 使用 `@click.stop` 阻止事件冒泡：

```vue
<Card clickable @click="handleCardClick">
  <button @click.stop="handleButtonClick">按钮</button>
</Card>
```

### Q: 如何动态改变卡片属性？

**A**: 使用 `ref` 和响应式属性：

```vue
<template>
  <Card :shadow="currentShadow" :padding="currentPadding">
    内容
  </Card>
  <button @click="toggleShadow">切换阴影</button>
</template>

<script setup>
import { ref } from 'vue';

const currentShadow = ref('md');
const toggleShadow = () => {
  currentShadow.value = currentShadow.value === 'md' ? 'lg' : 'md';
};
</script>
```

### Q: 能否只显示某些 slot？

**A**: 可以，只需在模板中有条件地包含 slot：

```vue
<Card title="条件卡片">
  <p>总是显示</p>
  <template #footer v-if="showFooter">
    <button>底部操作</button>
  </template>
</Card>
```

## 📝 版本历史

### v2.0.0 (2024/01/15)

- ✨ 新增 `shadow` prop (4 个级别)
- ✨ 新增 `padding` prop (5 个级别)
- ✨ 新增 `corner` prop (圆角/直角)
- ✨ 新增 `clickable` prop 和交互效果
- ✨ 新增 `border` prop
- ✨ 新增 `title` 和 `action` slots
- 🎨 增强响应式设计
- 🌙 完整的暗黑模式支持
- ♿ 改进可访问性

### v1.0.0 (初始版本)

- 基础卡片容器
- 标题和底部 slot 支持
- 阴影级别控制

---

**组件名**: Card  
**当前版本**: 2.0.0  
**维护者**: AC_FS32 Team  
**最后更新**: 2024/01/15
