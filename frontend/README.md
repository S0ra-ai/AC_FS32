# 智巡 ZhiXun · 用户端 (frontend)

基于 **UniApp + Vue 3 + TypeScript** 的跨平台移动端控制台，主打 **iOS Style** 设计语言。

## 技术栈

| 层 | 选型 |
|----|------|
| 框架 | UniApp + Vue 3.4 + TypeScript 5.9 |
| 构建 | Vite (uni-cli) |
| 状态 | Pinia |
| UI 基线 | iOS Style 自研基础组件 + tm-ui (uni_modules) |
| 网络 | uni.request 封装 + WebSocket |
| 图表 | ECharts 5 |
| 鉴权 | JWT + RBAC (admin / teacher / viewer / operator) |

## 目录结构

```
frontend/
├── src/
│   ├── pages/              # 业务页面（首页 / 设备 / 对话 / 健身 / 管理 / 教师端）
│   ├── components/
│   │   ├── _base/          # iOS Style 基础组件（Button / Card / Input / Modal ...）
│   │   └── ...             # 业务组件
│   ├── composables/        # Composition API 复用逻辑
│   ├── stores/             # Pinia stores
│   ├── api/                # 后端接口封装
│   ├── theme/              # 设计令牌 / 主题变量
│   ├── utils/              # 工具方法
│   ├── static/             # 静态资源（tabbar 图标等）
│   └── uni_modules/        # 第三方 uni 插件
├── package.json
└── README.md               # 本文件
```

## 开发命令

```bash
cd frontend
npm install

# H5 开发（默认 http://localhost:5173）
npm run dev:h5

# H5 生产构建（产物在 dist/build/h5）
npm run build:h5

# 类型检查
npm run type-check

# 其他平台
npm run dev:app          # App 端调试
npm run dev:mp-weixin    # 微信小程序
npm run build:app
npm run build:mp-weixin
```

## 环境要求

- Node.js >= 16
- npm >= 7

## 配置约定

- 后端 API 基址、WebSocket 地址等运行时配置统一通过 `src/config/` 与环境变量管理
- 不要在组件里硬编码接口地址
- 设计令牌（颜色、间距、字号、圆角）统一在 `src/theme/` 定义，禁止散落 `#hex` 字面量

## 部署

参见 [`doc/DEPLOYMENT.md`](../doc/DEPLOYMENT.md)。

## 设计语言

iOS Style 设计规范、组件用法与令牌清单参见 [`doc/UI_GUIDE.md`](../doc/UI_GUIDE.md)（DOC-03 任务交付）。

## 文档约束

- 不要在 `frontend/` 根或 `src/components/_base/` 下创建 `*_DELIVERY*` / `*_VERIFICATION*` / `*_COMPLETION*` / `SKELETON_*` 等 AI 过程性文档
- 任何长期文档进 `doc/`；运行截图进 `doc/images/` 或 `bak/screenshots/`
- 历史 AI 交付报告已归档至 `bak/frontend-docs-v1.34/`
