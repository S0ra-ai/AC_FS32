/**
 * =========================================
 * 提交消息模板
 * =========================================
 * 
 * 这个文件展示了如何为本次 ADM 设计系统迁移提交 commit 消息
 * 
 * Git Commit 应包括：
 * 1. Type: feat/fix/docs/chore/refactor
 * 2. Scope: 影响范围 (design-system, components, docs, config)
 * 3. Subject: 简短描述 (50 字以内)
 * 4. Body: 详细说明（可选）
 * 5. Footer: 相关 Issue 或 Breaking Changes（可选）
 */

// ============================================
// 建议的 Commit 消息
// ============================================

feat(design-system): 建立完整的 Ant Design Mobile 设计系统

- 添加颜色、排版、间距系统定义
- 创建 150+ 工具类 CSS
- 实现 Button, Card, Input, ResponsiveLayout 基础组件
- 支持暗黑模式和 6 个响应式断点
- 编写完整的系统文档（45k+ 字）

关闭相关设计系统任务。

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

// 简化版本（如果是单个 commit）

feat(design-system): ADM 设计系统基础建设完成

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

// 分步骤的多个 commit

1️⃣ feat(config): 添加 ant-design-mobile 依赖并配置 Vite

feat(config): 依赖和配置更新

- 添加 ant-design-mobile@^5.32.0
- 添加 @ant-design/icons-vue@^7.0.1
- 配置 Vite alias: @
- 配置优化依赖以支持 tree-shake

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

2️⃣ feat(theme): 创建设计系统核心文件

feat(theme): 颜色、排版、间距系统

- src/theme/colors.ts: 25+ 颜色定义
- src/theme/typography.ts: 10 种排版规则
- src/theme/spacing.ts: 4px 网格间距系统
- src/theme/variables.css: 50+ CSS 变量
- src/theme/overrides.ts: ADM 组件定制

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

3️⃣ feat(styles): 全局样式和工具类

feat(styles): 全局样式和 150+ 工具类

- src/styles/global.css: HTML 重置和基础样式
- src/styles/utilities.css: Flex, Grid, 文本, 颜色, 间距工具类
- src/styles/responsive.css: 6 断点响应式规则
- 支持暗黑模式、触摸优化、打印样式

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

4️⃣ feat(components): 基础组件库

feat(components): 4 个基础组件

- src/components/_base/Button.vue: 多 variant、多 size、加载状态
- src/components/_base/Card.vue: 卡片容器，支持阴影级别
- src/components/_base/Input.vue: 完整的验证和提示状态
- src/components/_layout/ResponsiveLayout.vue: 响应式布局

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

5️⃣ docs(design-system): 完整文档

docs(design-system): 45k+ 字完整文档

- frontend/QUICK_START.md: 30 秒快速上手
- frontend/INTEGRATION_GUIDE.md: 详细集成指南
- frontend/CHECKLIST.md: 实施检查清单
- frontend/DELIVERY.md: 交付物清单
- src/theme/DESIGN_SYSTEM.md: 系统完整文档

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>

---

// ============================================
// Commit 后续操作
// ============================================

# 本地验证
npm install                    # 安装依赖
npm run dev:h5                 # 启动开发服务器

# 浏览器测试
# 打开 http://localhost:9000
# - 检查样式是否正确应用
# - 测试响应式（移动 / 平板 / 桌面）
# - 测试暗黑模式切换

# 提交到远端
git push origin feature/design-system

# 创建 Pull Request
# 描述: 完整的 ADM 设计系统基础建设
# 标签: design-system, frontend, migration
