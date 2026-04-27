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
│   ├── pages/              # 业务页面（Today / Devices / Chat / Tasks / Me）
│   ├── components/
│   │   ├── _base/          # iOS Style 基础组件（Button / Card / Input / Modal ...）
│   │   └── ...             # 业务组件
│   ├── composables/        # Composition API 复用逻辑
│   ├── store/              # Pinia domain stores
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
- WebSocket 统一通过 `src/utils/ReconnectingWS.ts` / `src/utils/websocket.ts` 创建：30s 心跳、约 60s idle timeout、指数退避重连；认证失败 close code `4000`-`4002` 不重连
- 设计令牌（颜色、间距、字号、圆角）统一在 `src/theme/` 定义，禁止散落 `#hex` 字面量



## Primary navigation (DS-05)

User-facing navigation is limited to five primary tabs: `Today`, `Devices`, `Chat`, `Tasks`, and `Me`.
The mobile H5 bottom bar and desktop sidebar share `src/config/navigation.ts`, render through the DS-04 iOS base tab/sidebar surfaces, and use the Lucide-backed `BaseIcon` system instead of emoji.
Deprecated fitness, teacher, and admin pages remain addressable for compatibility, but they are not exposed from primary tabs or the Me page.

## API 层约定（DS-07）

统一从 `@/api` 引入新代码所需的 API 模块、类型与请求工具；旧路径 `@/api/modules/*` 暂保留兼容现有页面。

| 导出 | 后端前缀 | 说明 |
|------|----------|------|
| `auth` / `authApi` | `/api/auth` | `login`、`register`、`refreshToken`、`me`；`me` 用于刷新当前用户资料 |
| `devices` / `deviceApi` | `/api/devices` + `/api/streams` | 设备列表/详情/注册/更新/删除，相机 MJPEG URL；列表响应会规范化 `device_id`、`platform_type`、`is_online` 为前端 `Device` |
| `control` | `/api/control` | Action Registry、标准动作下发、移动/灯光/建图快捷命令 |
| `maps` / `mapApi` | `/api/maps` | 地图列表、建图 session、session 查询、地图图像与删除 |
| `conversation` / `conversationApi` | `/api/conversation` | 文本/语音对话、历史列表/详情、动作结果、对话 WebSocket |
| `system` / `systemApi` | `/api/system` | 系统状态、性能、模块、HAL、配置、关机 |
| `analytics` / `analyticsApi` | `/api/analytics` | 遥测查询、设备摘要；`statsApi` 是兼容首页旧统计接口的 alias |
| `tasks` / `tasksApi` | — | 自主巡检后端未开放，`startAutonomyTask()` 明确抛出 `missing_endpoint`，禁止返回假成功 |

请求统一走 `src/api/request.ts`：

- `api_base_url` 运行时配置，默认 `http://localhost:8000`；`setBaseUrl()` 会写入本地存储。
- 自动注入 `Authorization: Bearer <token>`。
- 2xx 响应保留后端 envelope；`success: false` 会抛出 `ApiError`。模块可用 `unwrapEnvelope<T>()` 取 `data`。
- 非 2xx 响应统一分类为 `auth` / `forbidden` / `not_found` / `conflict` / `validation` / `rate_limit` / `server` / `network` / `missing_endpoint` / `unknown`。
- 401 默认清理 `token`、`user` 并跳转登录页；如需自定义，用 `setUnauthorizedHandler()`。
- 不允许静默吞错；store 必须记录 `error` 或推送 `notifications` 后再按业务决定是否继续抛出。
- BE-01 已废弃的 `fitnessApi` / `teacherApi` 仅从 `@/api` 保留兼容导出，新页面不得继续依赖。

## Pinia Store 分层（DS-06）

统一从 `@/store` 或明确的 `@/store/<domain>` 引入：

| Store | 文件 | 职责 |
|-------|------|------|
| `useAuthStore` | `src/store/auth.ts` | JWT token、用户会话、登录/登出、token 刷新、基于现有 token 的 me 刷新 |
| `useDevicesStore` | `src/store/devices.ts` | 设备列表、当前设备、在线/离线与分组筛选、控制指令入口 |
| `useDeviceStore` | `src/store/device.ts` | 兼容旧页面的 alias，后续新代码使用 `useDevicesStore` |
| `useConversationStore` | `src/store/conversation.ts` | 活跃会话、历史缓存、发送状态、WS 消息接入钩子 |
| `useTasksStore` | `src/store/tasks.ts` | 建图/构建/自主巡检任务、active jobs、进度状态 |
| `useNotificationsStore` | `src/store/notifications.ts` | 通知队列、未读数、severity 分组、toast 桥接 |
| `useMeStore` | `src/store/me.ts` | 个人偏好（theme/layout/locale）与资料摘要 |
| `useSystemStore` | `src/store/system.ts` | 系统监控与 HAL/模块状态（既有） |

约定：新 Store 优先从 `@/api` 导入标准 wrapper；缺失后端能力时调用 API 层 typed placeholder，不在 store 内硬编码新 endpoint 或返回假成功。错误必须记录到 `error` 状态并通过 `notifications` 或现有 toast 暴露，不做静默吞错。

当前后端缺口：
- `auth/me` 已由 `authApi.me()` 封装；离线或旧后端失败时 `auth.refreshMe()` 会记录警告并回退 JWT / 本地会话摘要。
- 自主巡检任务 API 尚未开放；`tasksApi.startAutonomyTask()` 和 `tasks.registerAutonomyTask()` 会抛出明确错误，不再登记假成功任务。

## 部署

参见 [`doc/DEPLOYMENT.md`](../doc/DEPLOYMENT.md)。

## 设计语言

iOS Style 设计规范、组件用法与令牌清单参见 [`doc/UI_GUIDE.md`](../doc/UI_GUIDE.md)（DOC-03 任务交付）。

### 反馈层（DS-08）

- 全局 Toast/HUD 由 `src/App.vue` 挂载 `src/components/Toast.vue`，业务代码统一调用 `@/utils/toast`，不要直接使用 `uni.showToast`。
- API 请求失败会抛出 `ApiError` 并接入同一 Toast/HUD；Store 捕获错误时仍需写入 `error` 状态或 `notifications`，禁止返回“成功形状”的假 fallback。
- 页面级异常使用 `src/components/ErrorBoundary.vue` 包裹关键区域；全局 Vue `errorHandler` 兜底记录日志并提示用户。
- 加载态优先使用 `src/components/Skeleton.vue` 或 `src/components/_base/Skeleton.vue`，保持路由加载、列表加载和卡片加载一致。

## 文档约束

- 不要在 `frontend/` 根或 `src/components/_base/` 下创建 `*_DELIVERY*` / `*_VERIFICATION*` / `*_COMPLETION*` / `SKELETON_*` 等 AI 过程性文档
- 任何长期文档进 `doc/`；运行截图进 `doc/images/` 或 `bak/screenshots/`
- 历史 AI 交付报告已归档至 `bak/frontend-docs-v1.34/`
