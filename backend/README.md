# AC_FS32 Backend

**智能机器人云端控制服务**

![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-red)
![MQTT](https://img.shields.io/badge/MQTT-Paho--2.0-660066)

基于 FastAPI 的后端服务，提供设备管理、远程控制、SLAM 建图、智能对话、健身互动等功能。通过 MQTT 与机器人端通信，通过 WebSocket 向前端推送实时数据。

---

## 目录结构

```
backend/
├── main.py                 # FastAPI 应用入口，生命周期管理，路由挂载
├── config.py               # 全局配置 (pydantic-settings，.env 加载)
├── __init__.py
├── auth/                   # 认证模块
│   ├── router.py           # 注册/登录/刷新/用户信息 路由
│   ├── jwt_handler.py      # JWT 令牌签发与验证
│   └── schemas.py          # 认证相关数据模型
├── devices/                # 设备管理
│   ├── router.py           # 设备 CRUD + 状态查询 路由
│   └── schemas.py          # 设备数据模型
├── control/                # 设备控制
│   ├── router.py           # 发送指令/紧急停止 路由
│   └── schemas.py          # 控制指令数据模型
├── mapping/                # SLAM 地图
│   ├── router.py           # 地图 CRUD + 启停建图 路由
│   └── schemas.py          # 地图数据模型
├── analytics/              # 遥测分析
│   ├── router.py           # 遥测查询/统计/清理 路由
│   └── schemas.py          # 遥测数据模型
├── fitness/                # 健身互动
│   ├── router.py           # 运动记录/统计/排行榜 路由
│   └── schemas.py          # 运动数据模型
├── conversation/           # 智能对话
│   ├── router.py           # 文字/语音对话 + WebSocket 路由
│   ├── engine.py           # 对话引擎 (LLM + 意图解析)
│   ├── llm_client.py       # LLM 客户端 (OpenAI 兼容)
│   ├── workflow_planner.py # 工作流规划器
│   ├── command_builder.py  # 指令构建器
│   ├── context_manager.py  # 上下文管理
│   └── schemas.py          # 对话数据模型
├── system/                 # 系统管理
│   └── router.py           # 系统状态/配置 路由
├── database/               # 数据层
│   ├── init_db.py          # 数据库初始化 + 默认管理员创建
│   ├── models.py           # SQLAlchemy ORM 模型
│   └── session.py          # 数据库会话工厂
├── mqtt_bridge/            # MQTT 桥接
│   ├── client.py           # MQTT 客户端 (订阅/发布/自动重连)
│   └── handlers.py         # 消息处理器 (遥测/状态/事件/健身)
├── streaming/              # 流式数据
│   ├── lidar_receiver.py   # LiDAR 数据接收 (msgpack)
│   └── ws_server.py        # WebSocket 连接管理器
└── schemas/                # 公共数据模型
    └── common.py           # ApiResponse, PaginatedResponse
```

---

## 快速启动

### 本地开发

```bash
# 1. 安装依赖 (需要 Python 3.11)
uv sync

# 2. 配置环境变量 (可选，默认使用 SQLite)
cp .env.example .env
# 编辑 .env 设置 SECRET_KEY, MQTT_BROKER 等

# 3. 启动服务
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker 部署

```bash
docker compose up -d
# 后端:    http://localhost:8000
# MQTT:    localhost:1883
# Swagger: http://localhost:8000/docs
```

### 访问地址

| 地址 | 说明 |
|------|------|
| `http://localhost:8000` | 后端 API |
| `http://localhost:8000/docs` | Swagger 交互文档 |
| `http://localhost:8000/redoc` | ReDoc API 文档 |
| `http://localhost:8000/api/health` | 健康检查 |

---

## API 概览

### 认证 (`/api/auth`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/register` | 用户注册 | 无 |
| POST | `/login` | 用户登录 | 无 |
| POST | `/refresh` | 刷新令牌 | JWT |
| GET | `/me` | 当前用户信息 | JWT |

### 设备管理 (`/api/devices`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 设备列表 | JWT |
| GET | `/{device_id}` | 设备详情 | JWT |
| POST | `/register` | 注册设备 | JWT |
| PUT | `/{device_id}` | 更新设备 | JWT |
| DELETE | `/{device_id}` | 删除设备 | JWT (admin) |
| GET | `/{device_id}/status` | 设备遥测状态 | JWT |

### 远程控制 (`/api/control`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/{device_id}/command` | 发送控制指令 | JWT |
| POST | `/{device_id}/stop` | 紧急停止 | JWT |

**支持的指令** (`action` 字段):
`move`, `stop`, `set_led`, `play_sound`, `start_mapping`, `stop_mapping`, `calibrate`

### SLAM 地图 (`/api/maps`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 地图列表 | JWT |
| GET | `/{map_id}` | 地图详情 + Base64 栅格数据 | JWT |
| GET | `/{map_id}/image` | 地图 PNG 图片 | JWT |
| POST | `/{device_id}/start` | 启动建图 | JWT |
| POST | `/{device_id}/stop` | 停止建图并保存 | JWT |
| DELETE | `/{map_id}` | 删除地图 | JWT |

### 遥测分析 (`/api/analytics`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/telemetry` | 查询遥测数据 | JWT |
| GET | `/summary/{device_id}` | 设备遥测摘要 | JWT |
| DELETE | `/cleanup` | 清理旧数据 | JWT (admin) |

### 健身互动 (`/api/fitness`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/sessions` | 运动记录列表 | JWT |
| POST | `/sessions` | 创建运动记录 | JWT |
| GET | `/stats/{device_id}` | 运动统计 | JWT |
| GET | `/leaderboard` | 排行榜 | JWT |

### 智能对话 (`/api/conversation`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/chat` | 文字对话 | 无 |
| POST | `/voice` | 语音对话 (Base64 音频) | 无 |
| POST | `/voice/upload` | 语音对话 (文件上传) | JWT |
| GET | `/history` | 对话历史 (分页) | JWT |
| GET | `/history/list` | 用户会话列表 | JWT |
| DELETE | `/history/{conversation_id}` | 删除指定会话 | JWT |
| WS | `/ws/{device_id}` | 实时对话 WebSocket | Token |

### 系统管理 (`/api/system`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/status` | 系统状态 | JWT |
| GET | `/config` | 系统配置 | JWT |
| PUT | `/config` | 更新配置 (LLM) | JWT |
| GET | `/performance` | CPU/内存/磁盘/运行时间 | JWT |
| GET | `/modules` | 已加载路由模块列表 | JWT |
| GET | `/hal` | 设备在线状态 + 遥测数据 | JWT |
| POST | `/shutdown` | 优雅关机 | Admin |

### 健身模块 (`/api/fitness`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/exercise-types` | 可用运动类型列表 | JWT |
| GET | `/sessions` | 查询训练会话 | JWT |
| POST | `/sessions` | 创建训练会话 | JWT |
| GET | `/stats` | 当前用户聚合统计 | JWT |
| GET | `/stats/{device_id}` | 指定设备统计 | JWT |
| GET | `/leaderboard` | 排行榜 | JWT |

### WebSocket 端点

| 路径 | 说明 |
|------|------|
| `/ws` | 通用系统监控广播 |
| `/ws/fitness` | 健身实时数据广播 |
| `/ws/stream/{device_id}` | 机器人 LiDAR 流数据上报 (msgpack) |
| `/ws/monitor/{device_id}` | 前端监控数据推送 |
| `/api/conversation/ws/{device_id}` | 实时对话 (Token 认证) |

### 健康检查

| 路径 | 说明 |
|------|------|
| `GET /api/health` | 返回 `{status: "ok", service, version}` |

---

## 数据库模型

使用 SQLAlchemy ORM，默认 SQLite (`data/ac_fs32.db`)。

| 表名 | 说明 | 关键字段 |
|------|------|---------|
| `users` | 用户认证 | id, username (unique), password_hash, role, is_active |
| `devices` | 注册设备 | device_id (unique), name, platform_type (1=小车, 2=小狗), is_online |
| `telemetry_records` | 遥测数据 | device_id (FK), battery_mv, cpu_temp, imu_data (JSON) |
| `maps` | SLAM 地图 | device_id (FK), name, resolution, width, height, grid_data (BLOB) |
| `conversation_messages` | 对话记录 | user_id (FK), device_id, role, content |
| `exercise_sessions` | 运动记录 | device_id (FK), exercise_type, rep_count, duration_sec |

**首次启动**：自动创建所有表 + 默认管理员账号 (随机密码输出到日志)。

---

## MQTT 通信

### 订阅主题

| 主题模式 | QoS | 说明 |
|---------|-----|------|
| `ac_fs32/+/telemetry` | 0 | 传感器遥测 (电池/温度/IMU) |
| `ac_fs32/+/status` | 1 | 设备心跳与状态 |
| `ac_fs32/+/events` | 1 | 设备事件 (错误/状态变更) |
| `ac_fs32/+/fitness` | 1 | 运动追踪事件 |

### 发布主题

| 主题模式 | QoS | 说明 |
|---------|-----|------|
| `ac_fs32/{device_id}/command` | 1 | 控制指令下发 |

### 连接参数

- **Broker**: 可配置 (默认 `fs.k1d.tech:8883`)
- **TLS**: 支持 (默认启用)
- **重连策略**: 指数退避 (1s ~ 120s)
- **心跳**: 60s keepalive

---

## 配置

通过环境变量或 `.env` 文件配置 (基于 pydantic-settings):

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DATABASE_URL` | `sqlite:///./data/ac_fs32.db` | 数据库连接串 |
| `SECRET_KEY` | *(开发密钥)* | JWT 签名密钥 (**生产环境必须修改**) |
| `JWT_ALGORITHM` | `HS256` | JWT 算法 |
| `JWT_EXPIRE_MINUTES` | `1440` | 令牌过期时间 (24h) |
| `MQTT_BROKER` | `fs.k1d.tech` | MQTT 服务器地址 |
| `MQTT_PORT` | `8883` | MQTT 端口 |
| `MQTT_USE_TLS` | `true` | 启用 TLS |
| `MQTT_USERNAME` | *(空)* | MQTT 用户名 |
| `MQTT_PASSWORD` | *(空)* | MQTT 密码 |
| `LLM_BASE_URL` | `http://localhost:11434/v1` | LLM API 地址 |
| `LLM_MODEL` | `qwen2.5:7b` | LLM 模型名称 |
| `LLM_API_KEY` | *(空)* | LLM API 密钥 |
| `CORS_ORIGINS` | `localhost:3000,5173` | 允许的跨域来源 |

---

## Docker

### docker-compose.yml

| 服务 | 镜像 | 端口 | 说明 |
|------|------|------|------|
| backend | ac_fs32-backend | 8000 | FastAPI 后端 |
| mosquitto | eclipse-mosquitto:2 | 1883 | MQTT Broker |
| nginx | nginx:alpine | 80 | 反向代理 (可选) |

### Dockerfile (多阶段构建)

```
Stage 1: frontend-build (Node 20)
  → 编译 Vue 3 前端

Stage 2: backend (Python 3.11-slim)
  → 安装 Python 依赖
  → 复制后端源码 + 前端产物
  → 暴露 8000 端口
  → 入口: uvicorn backend.main:app
```

**健康检查**: `curl -f http://localhost:8000/docs` (30s 间隔)

---

## 认证与安全

- **JWT 令牌认证**: 所有需认证接口通过 `Authorization: Bearer <token>` 验证
- **角色权限**: `admin` (全部权限) / `operator` (操作权限) / `viewer` (只读)
- **密码加密**: bcrypt 哈希
- **CORS 策略**: 白名单模式
- **安全警告**: 启动时检测默认 SECRET_KEY 并输出警告

---

## 技术栈

| 组件 | 技术 | 版本 |
|------|------|------|
| Web 框架 | FastAPI | >= 0.115 |
| ASGI 服务器 | Uvicorn | >= 0.34 |
| ORM | SQLAlchemy | >= 2.0 |
| 认证 | PyJWT + Passlib[bcrypt] | >= 2.8 / >= 1.7 |
| MQTT | Paho-MQTT | >= 2.0 |
| LLM | OpenAI SDK (兼容) | >= 1.0 |
| 序列化 | msgpack | >= 1.0 |
| 配置 | pydantic-settings | >= 2.0 |
