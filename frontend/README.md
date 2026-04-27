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
│   ├── pages/              # 业务页面（首页 / 设备 / 对话 / 地图 / 设置）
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

约定：Store 只调用 `src/api/modules/*` 中已有 wrapper；缺失后端能力时保留本地占位状态并在代码/文档写明 TODO，不在 store 内硬编码新 endpoint。错误必须记录到 `error` 状态并通过 `notifications` 或现有 toast 暴露，不做静默吞错。

当前后端缺口：
- `auth/me` 无现有 wrapper，`auth.refreshMe()` 仅从 JWT / 本地会话刷新用户摘要。
- 自主巡检任务 API 尚未封装，`tasks.registerAutonomyTask()` 仅登记本地占位任务，待后端 wrapper 落地后替换。

## 部署

参见 [`doc/DEPLOYMENT.md`](../doc/DEPLOYMENT.md)。

## 设计语言

iOS Style 设计规范、组件用法与令牌清单参见 [`doc/UI_GUIDE.md`](../doc/UI_GUIDE.md)（DOC-03 任务交付）。

## 文档约束

- 不要在 `frontend/` 根或 `src/components/_base/` 下创建 `*_DELIVERY*` / `*_VERIFICATION*` / `*_COMPLETION*` / `SKELETON_*` 等 AI 过程性文档
- 任何长期文档进 `doc/`；运行截图进 `doc/images/` 或 `bak/screenshots/`
- 历史 AI 交付报告已归档至 `bak/frontend-docs-v1.34/`
