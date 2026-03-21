# AC_FS32 Frontend

> 基于 **UniApp + Vue 3 + TypeScript + TMUI 3.2** 的跨平台移动端控制台

## 技术栈

| 技术 | 版本 | 说明 |
|------|------|------|
| UniApp | CLI 4.x | 跨平台框架 (H5 / App / 小程序) |
| Vue 3 | 3.5+ | Composition API + `<script setup>` |
| TypeScript | 5.9 | 类型安全 |
| TMUI | 3.2 | UI 组件库 (remixicon 图标) |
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
├── pages/                  # 页面
│   ├── index/              # 首页 (仪表盘)
│   ├── login/              # 登录 (记住密码/忘记密码)
│   ├── register/           # 用户注册
│   ├── devices/            # 设备列表 + 详情
│   ├── conversation/       # AI 对话 (历史持久化)
│   ├── fitness/            # 健身追踪
│   ├── map/                # 地图/建图
│   ├── settings/           # 设置
│   ├── admin/              # 管理后台 (6 页, admin 角色)
│   │   ├── dashboard/      # 管理仪表盘 (统计/趋势/快捷操作)
│   │   ├── teachers/       # 教师管理 (CRUD/重置密码)
│   │   ├── students/       # 学生管理 (CRUD/调班/封禁)
│   │   ├── classes/        # 班级管理 (年级/班主任/学生)
│   │   ├── exercises/      # 运动项目字典 (启用/禁用)
│   │   └── logs/           # 系统操作日志 (时间线/筛选)
│   ├── teacher/            # 教师端 (4 页, teacher 角色)
│   │   ├── dashboard/      # 教师仪表盘 (KPI/进度/预警)
│   │   ├── tasks/          # 任务发布 (学生/运动/目标)
│   │   ├── grades/         # 学生成绩 (卡片/详情/进度)
│   │   └── profile/        # 个人资料 (编辑/密码)
│   └── error/              # 404 错误页
├── components/             # 公共组件
│   ├── control-pad/        # 遥控摇杆
│   ├── desktop-sidebar/    # 桌面端侧边栏导航 (>=768px)
│   └── error-state/        # 错误/空状态
├── store/                  # Pinia 状态管理
│   ├── auth.ts             # 认证 (登录/Token)
│   ├── device.ts           # 设备管理
│   └── system.ts           # 系统状态 (连接/性能/模块)
├── api/                    # API 封装
│   ├── request.ts          # uni.request 封装 (Token/401/429)
│   ├── auth.ts             # 认证 API
│   ├── device.ts           # 设备 API
│   ├── fitness.ts          # 健身 API
│   └── modules/            # 扩展 API 模块
│       ├── admin.ts        # 管理后台 (22 个方法)
│       ├── teacher.ts      # 教师端 (5 个方法)
│       └── achievement.ts  # 成就系统 (3 个方法)
├── utils/
│   └── websocket.ts        # WebSocket 封装 (自动重连/ping-pong)
├── uni_modules/
│   └── tm-ui/              # TMUI 3.2 组件库
├── static/                 # 静态资源 (TabBar 图标)
├── App.vue                 # 根组件 (路由守卫/全局样式)
├── main.ts                 # 入口 (Pinia + TMUI 注册)
└── pages.json              # 路由 + TabBar + easycom 配置
```

## 页面说明

| 页面 | 路径 | 功能 |
|------|------|------|
| 首页 | `/pages/index/index` | 系统仪表盘、统计卡片、快捷操作 |
| 登录 | `/pages/login/login` | 用户名/密码登录, 记住密码, 忘记密码 |
| 注册 | `/pages/register/register` | 新用户注册 (用户名/密码/确认密码) |
| 设备列表 | `/pages/devices/devices` | 设备注册/删除/在线状态 |
| 设备详情 | `/pages/devices/detail` | 遥控、遥测历史、设备信息 |
| AI 对话 | `/pages/conversation/conversation` | 语音/文字对话, 历史持久化, Action 执行 |
| 健身追踪 | `/pages/fitness/fitness` | 运动计数、排行榜 |
| 地图 | `/pages/map/map` | SLAM 建图控制 |
| 设置 | `/pages/settings/settings` | 服务器/MQTT/AI模型/账户配置 |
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

默认连接 `http://localhost:9090`，可在设置页修改。

API 端点：
- REST：`/api/v1/*`
- WebSocket：`/ws/system`、`/ws/fitness`、`/ws/device/{id}`

认证方式：JWT Token（登录后自动注入请求头）
