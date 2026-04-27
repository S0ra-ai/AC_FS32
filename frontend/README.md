# AC_FS32 Frontend

> 基于 **UniApp + Vue 3 + TypeScript + Ant Design Mobile** 的跨平台移动端控制台

## 🎨 设计系统升级

本项目已完整迁移至 **Ant Design Mobile** 设计系统，提供：

- ✅ **完整的颜色系统** - 25+ 颜色定义，支持暗黑模式
- ✅ **标准化排版** - h1-h6 标题、正文、代码等
- ✅ **4px 间距网格** - 统一的间距规则
- ✅ **响应式设计** - 6 个断点，移动优先
- ✅ **150+ 工具类** - 快速布局和样式
- ✅ **4 个基础组件** - Button, Card, Input, ResponsiveLayout
- ✅ **50+ CSS 变量** - 完全可定制
- ✅ **完整文档** - 45k+ 字文档和示例

### 快速链接

- 📖 [快速开始指南](./QUICK_START.md)
- 🔧 [集成指南](./INTEGRATION_GUIDE.md)
- ✅ [实施检查清单](./CHECKLIST.md)
- 📦 [交付物清单](./DELIVERY.md)
- 🎨 [完整设计系统文档](./src/theme/DESIGN_SYSTEM.md)

---

## 技术栈

| 技术 | 版本 | 说明 |
|------|------|------|
| UniApp | CLI 4.x | 跨平台框架 (H5 / App / 小程序) |
| Vue 3 | 3.5+ | Composition API + `<script setup>` |
| TypeScript | 5.9 | 类型安全 |
| Ant Design Mobile | 5.32+ | UI 组件库 + 设计系统 |
| Pinia | 2.x | 状态管理 |
| Vite | 6.x | 构建工具 |

## 快速开始

```bash
# 安装依赖
npm install

# H5 开发模式
npm run dev:h5

# H5 构建
npm run build:h5
```

开发服务器默认启动在 `http://localhost:5173`

## 目录结构

```
src/
├── pages/                  # 页面 (20 页)
│   ├── index/              # 首页 (仪表盘)
│   ├── login/              # 登录 (记住密码/忘记密码)
│   ├── register/           # 用户注册
│   ├── devices/            # 设备列表 + 详情
│   ├── conversation/       # AI 对话 (历史持久化)
│   ├── fitness/            # 健身追踪
│   ├── map/                # 地图/建图
│   ├── settings/           # 设置 (服务器 URL 配置)
│   ├── admin/              # 管理后台 (6 页, admin 角色)
│   │   ├── dashboard.vue   # 管理仪表盘 (统计/趋势/快捷操作)
│   │   ├── teachers.vue    # 教师管理 (CRUD/重置密码)
│   │   ├── students.vue    # 学生管理 (CRUD/调班/封禁)
│   │   ├── classes.vue     # 班级管理 (年级/班主任/学生)
│   │   ├── exercises.vue   # 运动项目字典 (启用/禁用)
│   │   └── logs.vue        # 系统操作日志 (时间线/筛选)
│   ├── teacher/            # 教师端 (4 页, teacher 角色)
│   │   ├── dashboard.vue   # 教师仪表盘 (KPI/进度/预警)
│   │   ├── tasks.vue       # 任务发布 (学生/运动/目标)
│   │   ├── grades.vue      # 学生成绩 (卡片/详情/进度)
│   │   └── profile.vue     # 个人资料 (编辑/密码)
│   └── error/              # 404 错误页
├── components/             # 公共组件 (4 个)
│   ├── control-pad/        # 遥控摇杆 (control-pad.vue)
│   ├── desktop-sidebar/    # 桌面端侧边栏导航 (>=768px)
│   ├── error-state/        # 错误/空状态
│   └── fitness-dashboard/  # 健身数据仪表盘 (fitness-dashboard.vue)
├── store/                  # Pinia 状态管理
│   ├── auth.ts             # 认证 (登录/Token/用户信息)
│   ├── device.ts           # 设备管理 (列表/注册/删除)
│   └── system.ts           # 系统状态 (连接/性能/模块/HAL)
├── api/                    # API 封装
│   ├── request.ts          # uni.request 封装 (Token/401/超时)
│   ├── index.ts            # 统一导出所有 API 模块
│   └── modules/            # API 模块 (9 个)
│       ├── auth.ts         # 认证 (登录/注册/刷新Token)
│       ├── device.ts       # 设备 (CRUD/指令发送)
│       ├── system.ts       # 系统 (状态/性能/模块/配置/HAL/关机)
│       ├── conversation.ts # AI 对话 (聊天/语音上传/历史)
│       ├── fitness.ts      # 健身 (会话/统计/排行榜/运动类型)
│       ├── map.ts          # 地图 (列表/图片/删除)
│       ├── admin.ts        # 管理后台 (22+ 方法, CRUD 全套)
│       ├── teacher.ts      # 教师端 (学生/运动类型/任务/统计)
│       └── achievement.ts  # 成就系统 (我的/可获得/检查)
├── utils/
│   └── websocket.ts        # WebSocket 封装 (自动重连/ping-pong, 设备级 /ws/monitor/{device_id})
├── uni_modules/
│   └── tm-ui/              # TMUI 3.2 组件库
├── static/                 # 静态资源 (TabBar 图标)
├── App.vue                 # 根组件 (路由守卫/全局样式)
├── main.ts                 # 入口 (Pinia + TMUI 注册)
└── pages.json              # 路由 + TabBar + easycom 配置
```

## 页面说明

共 **20 个页面**，按角色分为公共页面、管理员页面 (admin)、教师页面 (teacher)。

| 页面 | 路径 | 功能 |
|------|------|------|
| 首页 | `/pages/index/index` | 系统仪表盘、统计卡片、快捷操作 |
| 登录 | `/pages/login/login` | 用户名/密码登录, 记住密码, 忘记密码 |
| 注册 | `/pages/register/register` | 新用户注册 (用户名/密码/确认密码) |
| 设备列表 | `/pages/devices/devices` | 设备注册/删除/在线状态 |
| 设备详情 | `/pages/devices/detail` | 摄像头预览、遥控、遥测历史、设备信息 |
| AI 对话 | `/pages/conversation/conversation` | 语音/文字对话, 历史持久化, Action 执行 |
| 健身追踪 | `/pages/fitness/fitness` | 运动计数、排行榜 |
| 地图 | `/pages/map/map` | SLAM 建图控制 |
| 设置 | `/pages/settings/settings` | 服务器 URL/账户配置 |
| 管理仪表盘 | `/pages/admin/dashboard` | 统计卡片/打卡趋势/快捷操作 (admin) |
| 教师管理 | `/pages/admin/teachers` | 教师 CRUD/搜索/重置密码 (admin) |
| 学生管理 | `/pages/admin/students` | 学生 CRUD/班级筛选/调班/封禁 (admin) |
| 班级管理 | `/pages/admin/classes` | 班级 CRUD/年级/班主任绑定 (admin) |
| 运动项目 | `/pages/admin/exercises` | 运动项目字典/启用禁用 (admin) |
| 系统日志 | `/pages/admin/logs` | 操作日志时间线/类型筛选 (admin) |
| 教师仪表盘 | `/pages/teacher/dashboard` | KPI 卡片/能力进度/预警 (teacher) |
| 任务发布 | `/pages/teacher/tasks` | 学生选择/目标设定/历史记录 (teacher) |
| 学生成绩 | `/pages/teacher/grades` | 成绩卡片/详情弹窗/进度条 (teacher) |
| 教师资料 | `/pages/teacher/profile` | 个人信息编辑/修改密码 (teacher) |
| 404 | `/pages/error/404` | 错误页面 |

### TabBar 导航

底部 TabBar 包含 5 个标签页：

| 标签 | 页面 | 图标 |
|------|------|------|
| 首页 | `pages/index/index` | home.png |
| 设备 | `pages/devices/devices` | device.png |
| 对话 | `pages/conversation/conversation` | chat.png |
| 健身 | `pages/fitness/fitness` | fitness.png |
| 我的 | `pages/settings/settings` | settings.png |

默认字色 `#999999`，选中色 `#4361EE`。

## API 模块

### 请求配置 (`api/request.ts`)

| 配置项 | 值 | 说明 |
|--------|------|------|
| 默认 Base URL | `http://localhost:8000` | 可在设置页运行时修改，存入 localStorage |
| API 前缀 | `/api/*` | 所有接口以 `/api/` 开头 |
| 超时时间 | 15 秒 (15000ms) | — |
| 认证方式 | `Authorization: Bearer <token>` | Token 从 `localStorage('token')` 读取 |
| 401 处理 | 清除 token + user → 跳转登录页 | 自动重定向 |

> **注意**：前端代码默认 Base URL 为 `http://localhost:8000`。部署时需确保前端配置的 URL 与后端实际地址一致（可通过设置页修改，无需重新构建）。本项目**不使用 Vite 代理**，所有请求在运行时直接发往配置的后端地址。

### API 端点总览 (9 个模块)

所有 API 模块位于 `src/api/modules/`，通过 `src/api/index.ts` 统一导出。

#### auth.ts — 认证

| 方法 | 端点 | 说明 |
|------|------|------|
| `login()` | `POST /api/auth/login` | 用户名/密码登录 |
| `register()` | `POST /api/auth/register` | 用户注册 |
| `refreshToken()` | `POST /api/auth/refresh` | 刷新 Token |

导出接口：`LoginParams`、`LoginResult`

#### device.ts — 设备管理

| 方法 | 端点 | 说明 |
|------|------|------|
| `list()` | `GET /api/devices` | 设备列表 |
| `get(id)` | `GET /api/devices/{id}` | 设备详情 |
| `register(data)` | `POST /api/devices` | 注册设备 |
| `update(id, data)` | `PUT /api/devices/{id}` | 更新设备 |
| `remove(id)` | `DELETE /api/devices/{id}` | 删除设备 |
| `listActions()` | `GET /api/control/actions` | 查询共享 Action Registry |
| `sendAction(id, action, params?)` | `POST /api/control/{id}/command` | 发送产品级 op 控制指令 |
| `sendCommand(id, cmd)` | `POST /api/control/{id}/command` | 发送 `{ action, params }` 控制指令 |
| `sendDriveCommand(id, direction, speed)` | `POST /api/control/{id}/command` | 将摇杆方向转换为 `move.*` op |
| `stopMovement(id, emergency?)` | `POST /api/control/{id}/command` | 发送 `move.stop` |
| `setLed(id, on, blink?)` | `POST /api/control/{id}/command` | 发送 `peripheral.led` |
| `setRgb(id, r, g, b)` | `POST /api/control/{id}/command` | 发送 `peripheral.rgb` |
| `startMapping(id)` | `POST /api/control/{id}/command` | 发送 `mapping.start` |
| `stopMapping(id)` | `POST /api/control/{id}/command` | 发送 `mapping.stop` |
| `calibrateImu(id)` | `POST /api/control/{id}/command` | 发送 `calibration.imu` |
| `getCameraStreamUrl(id)` | — | 构造 MJPEG 流 URL（`/api/streams/{id}/camera.mjpg?token=`），供 `<image>` 标签加载 |

导出接口：`Device`

控制调用必须使用 `config/action_registry.json` 中的产品级 op。前端不再发送旧的 `{ type: "mapping" }`、`{ direction, speed }` 或 `{ type: "led" }` 作为后端控制协议；这些 UI 事件应在前端 API 层转换为 `{ action: "move.forward", params: {...} }` 等共享 Action Registry 形态。

#### system.ts — 系统状态

| 方法 | 端点 | 说明 |
|------|------|------|
| `getStatus()` | `GET /api/system/status` | 系统状态 |
| `getPerformance()` | `GET /api/system/performance` | 性能数据 |
| `getModules()` | `GET /api/system/modules` | 子模块列表 |
| `getConfig()` | `GET /api/system/config` | 系统配置 |
| `updateConfig(data)` | `PUT /api/system/config` | 更新配置 |
| `getHal()` | `GET /api/system/hal` | HAL 设备状态 |
| `shutdown(data?)` | `POST /api/system/shutdown` | 系统关机 |

#### conversation.ts — AI 对话

| 方法 | 端点 | 说明 |
|------|------|------|
| `chat(data)` | `POST /api/conversation/chat` | 文字对话 (message, device_id?, conversation_id?) |
| `uploadVoice(filePath, deviceId?)` | `POST /api/conversation/voice/upload` | 语音上传 |
| `listConversations(limit?)` | `GET /api/conversation/history/list` | 对话列表 (默认 20 条) |
| `getHistory(id, page?, limit?)` | `GET /api/conversation/history` | 对话历史 (默认第 1 页, 50 条) |
| `getActionResults(id, limit?)` | `GET /api/conversation/history/{id}/actions` | 会话动作受理/失败记录 |
| `deleteConversation(id)` | `DELETE /api/conversation/history/{id}` | 删除对话 |
| `createConversationWs(deviceId, token, opts?)` | `WS /api/conversation/ws/{deviceId}?token=...` | 创建实时对话 WebSocket |

对话页通过 WebSocket `/api/conversation/ws/{deviceId}` 实现实时流式对话：
- 发送消息后立即显示「正在思考...」typing indicator
- LLM 回复以 chunk 方式逐块拼接到气泡中
- 完成后附加 action 卡片，支持实时 action_result 推送更新
- WS 不可用时自动回退到 REST 调用

Action 卡片状态：`accepted`（命令通道已受理）、`rejected`、`failed`、`running`、`succeeded`、`timeout`、`aborted`。其中 `accepted` 只表示后端命令通道已经受理或发送，不能显示为机器人执行成功；最终成功必须来自车端 action result/observation。

设备详情页使用设备级 WebSocket `/ws/monitor/{device_id}` 接收 `action_result` 消息，并显示最近指令状态。前端 `/ws` 仍保留为通用系统监控通道，不应用来承载单设备动作结果。

云端相机查看使用后端 `/api/streams/{device_id}/camera.mjpg` 或 `/camera/latest`。没有真实机器人帧时后端返回不可用状态，前端应显示断流/不可用原因，不得展示占位视频当作真实画面。

#### fitness.ts — 健身追踪

| 方法 | 端点 | 说明 |
|------|------|------|
| `getSessions()` | `GET /api/fitness/sessions` | 健身会话列表 |
| `createSession(data)` | `POST /api/fitness/sessions` | 创建会话 |
| `getStats()` | `GET /api/fitness/stats` | 统计数据 |
| `getLeaderboard()` | `GET /api/fitness/leaderboard` | 排行榜 |
| `getExerciseTypes()` | `GET /api/fitness/exercise-types` | 运动类型列表 |

导出接口：`FitnessSession`、`FitnessStats`、`ExerciseTypeItem`

#### map.ts — 地图

| 方法 | 端点 | 说明 |
|------|------|------|
| `list()` | `GET /api/maps` | 地图列表 |
| `createSession(deviceId, data?)` | `POST /api/maps/{device_id}/sessions` | 创建建图会话和算力任务合同 |
| `getSession(sessionId)` | `GET /api/maps/sessions/{session_id}` | 查询建图会话状态 |
| `stopMapping(deviceId, name?)` | `POST /api/maps/{device_id}/stop` | 停止建图并保存当前地图 |
| `getImage(id)` | `GET /api/maps/{id}/image` | 地图图片 |
| `remove(id)` | `DELETE /api/maps/{id}` | 删除地图 |

地图页启动建图时调用 `createSession()`，由后端返回机器人上行流地址、设备级 WebSocket、算力任务 ID、source mode 和流帧合同。页面不得只把 `mapping.start` 当作成功建图；算力端返回候选产物后仍需质量门、车端验证和用户确认。

#### admin.ts — 管理后台 (22+ 方法)

| 方法 | 端点 | 说明 |
|------|------|------|
| `getDashboard()` | `GET /api/admin/dashboard` | 管理仪表盘数据 |
| `getUsers()` | `GET /api/admin/users` | 用户列表 |
| `getUser(id)` | `GET /api/admin/users/{id}` | 用户详情 |
| `updateUser(id, data)` | `PUT /api/admin/users/{id}` | 更新用户 |
| `deleteUser(id)` | `DELETE /api/admin/users/{id}` | 删除用户 |
| `resetUserPassword(id)` | `POST /api/admin/users/{id}/reset-password` | 重置密码 |
| `getTeachers()` | `GET /api/admin/teachers` | 教师列表 |
| `createTeacher(data)` | `POST /api/admin/teachers` | 创建教师 |
| `updateTeacher(id, data)` | `PUT /api/admin/teachers/{id}` | 更新教师 |
| `resetTeacherPassword(id)` | `POST /api/admin/teachers/{id}/reset-password` | 重置教师密码 |
| `getClasses()` | `GET /api/admin/classes` | 班级列表 |
| `createClass(data)` | `POST /api/admin/classes` | 创建班级 |
| `updateClass(id, data)` | `PUT /api/admin/classes/{id}` | 更新班级 |
| `getClassStudents(id)` | `GET /api/admin/classes/{id}/students` | 班级学生 |
| `bindClassTeacher(id, data)` | `POST /api/admin/classes/{id}/teacher` | 绑定班主任 |
| `getStudents()` | `GET /api/admin/students` | 学生列表 |
| `createStudent(data)` | `POST /api/admin/students` | 创建学生 |
| `transferStudent(id, data)` | `POST /api/admin/students/{id}/transfer` | 学生调班 |
| `toggleBanStudent(id)` | `POST /api/admin/students/{id}/ban` | 封禁/解封学生 |
| `getExerciseTypes()` | `GET /api/admin/exercise-types` | 运动项目列表 |
| `createExerciseType(data)` | `POST /api/admin/exercise-types` | 创建运动项目 |
| `updateExerciseType(id, data)` | `PUT /api/admin/exercise-types/{id}` | 更新运动项目 |
| `getLogs()` | `GET /api/admin/logs` | 操作日志 |

#### teacher.ts — 教师端

| 方法 | 端点 | 说明 |
|------|------|------|
| `getStudents()` | `GET /api/teacher/students` | 学生列表 |
| `getExerciseTypes()` | `GET /api/teacher/exercise-types` | 运动类型 |
| `createTask(data)` | `POST /api/teacher/tasks` | 创建任务 |
| `getTasks()` | `GET /api/teacher/tasks` | 任务列表 |
| `getStats()` | `GET /api/teacher/stats` | 教师统计 |

#### achievement.ts — 成就系统

| 方法 | 端点 | 说明 |
|------|------|------|
| `getMyAchievements()` | `GET /api/achievements` | 我的成就 |
| `getAvailable()` | `GET /api/achievements/available` | 可获得成就 |
| `checkAchievements()` | `POST /api/achievements/check` | 检查成就解锁 |

## WebSocket 连接

WebSocket 封装位于 `src/utils/websocket.ts`，提供四个工厂函数：

| 函数 | 路径 | 说明 |
|------|------|------|
| `createMonitorWs()` | `ws://{host}/ws` | 系统监控 WebSocket |
| `createFitnessWs()` | `ws://{host}/ws/fitness` | 健身数据实时推送 |
| `createDeviceWs(deviceId)` | `ws://{host}/ws/monitor/{device_id}` | 设备级监控 WebSocket |
| `createConversationWs(deviceId, token, opts?)` | `ws://{host}/api/conversation/ws/{device_id}?token={jwt}` | 实时对话 WebSocket（流式 chunk） |

连接参数：

| 参数 | 值 | 说明 |
|------|------|------|
| 初始重连延迟 | 3 秒 | 连接断开后首次重试 |
| 最大重连延迟 | 30 秒 | 指数退避上限 |
| 退避系数 | ×1.5 | 每次失败后延迟乘以 1.5 |
| Ping 间隔 | 30 秒 | 心跳保活 |

## Pinia 状态管理

| Store | 文件 | 主要状态 |
|-------|------|----------|
| `useAuthStore` | `store/auth.ts` | `token`、`user`、`isLoggedIn`、`currentUser` |
| `useDeviceStore` | `store/device.ts` | `devices`、`currentDevice`、`loading` |
| `useSystemStore` | `store/system.ts` | `connected`、`performance`、`modules`、`halDevices` |

## 摄像头预览 (Camera MJPEG)

设备详情页支持实时摄像头预览，通过后端 MJPEG 流中继实现。

### 架构

```
<image :src="cameraUrl" />
  ↓ GET /api/streams/{deviceId}/camera.mjpg?token=<jwt>
  ↓ 后端 StreamingResponse (multipart/x-mixed-replace)
  ↓ 逐帧 JPEG 推送
```

### 认证

`<img>` / `<image>` 标签无法发送 HTTP 头，因此 MJPEG 流通过 URL query 参数 `?token=` 传递 JWT。
后端 `_auth_mjpeg` 依赖优先使用 `Authorization` 头，fallback 到 `?token=` query 参数。

### 权限控制

仅 `admin`、`teacher`、`viewer`、`operator` 角色可查看摄像头预览。
权限不足时整个摄像头卡片不渲染（`v-if="canViewCamera"`）。

### 状态机

| 状态 | 触发条件 | 显示 |
|------|----------|------|
| `loading` | 初始加载、重连 | "连接中..." overlay |
| `live` | `@load` 事件 | 实时画面 |
| `error` | `@error` 事件 | "连接失败" overlay + 重连按钮 |

断流后自动重试（3 秒），也可手动点击"重新连接"按钮。

### API

| 方法 | 说明 |
|------|------|
| `deviceApi.getCameraStreamUrl(deviceId)` | 返回带 JWT 的 MJPEG 流完整 URL |

---

## 响应式布局

支持移动端和桌面端双模式，通过 CSS 媒体查询自适应：

| 视口 | 布局 | 导航方式 |
|------|------|----------|
| < 768px (移动) | 单列全宽 | 底部 TabBar |
| >= 768px (桌面) | 侧边栏 + 内容区 | 左侧固定导航栏 (200px) |

桌面端特性：
- `desktop-sidebar` 组件：渐变蓝背景，5 个导航项 + 版本号
- 首页统计卡片 4 列网格
- 设备列表 2 列网格
- 对话/设置页居中限宽

## TMUI 组件使用说明

### 安装方式

TMUI 3.2 通过 gitee 克隆安装，非 npm 包：

```bash
git clone https://gitee.com/LYTB/tmui-design.git
# 复制 src/uni_modules/tm-ui/ 和 src/hybrid/ 到项目
```

### 组件 API 注意事项

| 组件 | 注意 |
|------|------|
| `tm-button` | **无 `label` prop**，文字放 slot：`<tm-button>文字</tm-button>` |
| `tm-tag` | **无 `label` prop**，文字放 slot：`<tm-tag>文字</tm-tag>` |
| `tm-text` | 有 `label` prop，可直接使用 |
| `tm-cell` | 有 `title` / `desc` prop |
| `tm-button` size | 有效值：`xs` / `s` / `m` / `n` / `g` |
| `tm-icon` | 自动添加 `ri-` 前缀，传 `name="mic-2-line"` 而非 `"ri-mic-2-line"` |

### 可用图标子集

使用 remixicon，部分图标名称与标准 remixicon 不同：

- 麦克风：`mic-2-line` / `mic-2-fill`（无 `mic-line`）
- 锁：`lock-2-line` / `lock-2-fill`（无 `lock-line`）
- 其他常用：`user-line` / `send-plane-fill` / `wifi-line` / `add-line` / `smartphone-line`

## 跨平台适配

### H5 平台

- `uni.getRecorderManager()` 不可用，需 `#ifndef H5` 条件编译
- WebSocket 连接后端需同源或配置 CORS

### App 平台 (Android/iOS)

```bash
# 使用 HBuilderX 或 CLI 构建
npm run build:app
```

### 小程序

```bash
npm run build:mp-weixin
```

## 后端连接

前端代码默认 Base URL 为 `http://localhost:9090`（定义在 `api/request.ts`），可在**设置页**运行时修改（存入 localStorage，无需重新构建）。

> **部署提示**：后端 FastAPI 默认监听 `8000` 端口。如未做端口映射或反向代理，需在设置页将 URL 改为 `http://<host>:8000`。

API 端点：
- REST：`/api/*`（所有接口以 `/api/` 为前缀）
- WebSocket：`/ws`（系统监控）、`/ws/fitness`（健身数据）

认证方式：JWT Token（登录后自动注入 `Authorization: Bearer <token>` 请求头，401 时自动跳转登录页）
