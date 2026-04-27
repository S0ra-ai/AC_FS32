# AC_FS32 Backend

**智能机器人云端控制服务**

![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-red)
![MQTT](https://img.shields.io/badge/MQTT-Paho--2.0-660066)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063)

基于 FastAPI 的后端服务，提供设备管理、远程控制、SLAM 建图、智能对话、健身互动、成就系统、教师管理、后台管理等功能。通过 MQTT 与机器人端通信，通过 WebSocket 向前端推送实时数据。

---

## 目录结构

```
backend/
├── main.py                    # FastAPI 应用入口，生命周期管理，路由挂载，WebSocket 端点
├── config.py                  # 全局配置 (pydantic-settings，.env 加载)
├── __init__.py
├── auth/                      # 认证模块
│   ├── router.py              # 注册/登录/刷新/用户信息 路由
│   ├── jwt_handler.py         # JWT 令牌签发与验证
│   ├── schemas.py             # 认证相关数据模型
│   └── __init__.py
├── devices/                   # 设备管理
│   ├── router.py              # 设备 CRUD + 状态查询 路由
│   ├── schemas.py             # 设备数据模型
│   ├── manager.py             # 设备管理器（业务逻辑）
│   └── __init__.py
├── control/                   # 设备控制
│   ├── router.py              # 发送指令/紧急停止 路由
│   ├── schemas.py             # 控制指令数据模型
│   ├── command_builder.py     # 标准命令构建器
│   └── __init__.py
├── shared_action_registry.py   # 共享 Action Registry 加载、alias 归一化、Planner tool 生成
├── mapping/                   # SLAM 地图
│   ├── router.py              # 地图 CRUD + 启停建图 路由
│   ├── schemas.py             # 地图数据模型
│   ├── map_store.py           # 地图数据存储
│   ├── slam_processor.py      # SLAM 处理器
│   └── __init__.py
├── analytics/                 # 遥测分析
│   ├── router.py              # 遥测查询/统计/清理 路由
│   ├── schemas.py             # 遥测数据模型
│   ├── telemetry_store.py     # 遥测数据存储
│   └── __init__.py
├── fitness/                   # 健身互动
│   ├── router.py              # 运动类型/记录/统计/排行榜 路由
│   ├── schemas.py             # 运动数据模型
│   └── __init__.py
├── conversation/              # 智能对话
│   ├── router.py              # 文字/语音对话 + WebSocket 路由
│   ├── engine.py              # 对话引擎 (LLM + 意图解析)
│   ├── llm_client.py          # LLM 客户端 (OpenAI 兼容)
│   ├── workflow_planner.py    # 工作流规划器
│   ├── command_builder.py     # 对话指令构建器
│   ├── context_manager.py     # 上下文管理
│   ├── schemas.py             # 对话数据模型
│   └── __init__.py
├── system/                    # 系统管理
│   ├── router.py              # 系统状态/配置/性能/模块/HAL/关机 路由
│   └── __init__.py
├── admin/                     # 管理后台
│   ├── router.py              # 用户/教师/班级/学生/运动类型/日志 管理路由
│   ├── schemas.py             # 管理后台数据模型
│   └── __init__.py
├── achievements/              # 成就系统
│   ├── router.py              # 成就查询/检查 路由
│   ├── schemas.py             # 成就数据模型
│   └── __init__.py
├── teacher/                   # 教师端
│   ├── router.py              # 学生/运动类型/任务/统计 路由
│   ├── schemas.py             # 教师端数据模型
│   └── __init__.py
├── database/                  # 数据层
│   ├── models.py              # SQLAlchemy ORM 模型
│   ├── session.py             # 数据库会话工厂
│   ├── init_db.py             # 数据库初始化 + 默认管理员创建
│   └── __init__.py
├── mqtt_bridge/               # MQTT 桥接
│   ├── client.py              # MQTT 客户端 (订阅/发布/自动重连)
│   ├── handlers/              # 消息处理器（按主题拆分）
│   │   ├── telemetry.py       # 遥测数据处理
│   │   ├── control.py         # 控制指令处理
│   │   ├── events.py          # 设备事件处理
│   │   ├── fitness.py         # 运动追踪事件处理
│   │   └── __init__.py
│   └── __init__.py
├── streaming/                 # 流式数据
│   ├── router.py              # 相机状态/latest/MJPEG 路由
│   ├── camera_relay.py        # 最新真实相机帧缓存，不生成占位帧
│   ├── ws_server.py           # WebSocket 连接管理器
│   ├── lidar_receiver.py      # LiDAR 数据接收 (msgpack)
│   ├── map_broadcaster.py     # 地图数据广播
│   └── __init__.py
└── schemas/                   # 公共数据模型
    ├── common.py              # ApiResponse, PaginatedResponse
    └── __init__.py
```

---

## 快速启动

### 本地开发

```bash
# 1. 安装依赖 (需要 Python 3.11+)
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

后端包含 **11 个路由模块**，所有 API 统一前缀 `/api/`。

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
| POST | `/` | 注册新设备 | JWT |
| PUT | `/{device_id}` | 更新设备 | JWT |
| DELETE | `/{device_id}` | 删除设备 | JWT |
| GET | `/{device_id}/status` | 设备遥测状态 | JWT |

### 远程控制 (`/api/control`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/actions` | 查询共享 Action Registry 中后端可见动作 | JWT |
| POST | `/{device_id}/command` | 发送控制指令 | JWT |
| POST | `/{device_id}/stop` | 紧急停止 | JWT |

**支持的指令** (`action` 字段) 以仓库根目录 `config/action_registry.json` 为准。后端会归一化兼容旧别名（如 `forward`、`stop`、`set_led`）到产品级 op（如 `move.forward`、`move.stop`、`peripheral.led`），并拒绝 registry 之外的动作。后端返回或持久化的 `accepted` 只表示命令已被后端发送到设备通道，不代表机器人动作最终成功；最终成功必须由机器人侧 action result/observation 回传确认。

MQTT 控制消息同时携带 `command`、`action`、`op`、`params` 和 `command_id` 字段。车端 MQTT 客户端收到产品级 op 后会生成 `PlanCandidateEvent` 和 `PlanAcceptedEvent`，后续能力校验、命令仲裁、适配器事件、观察等待和最终结果由车端 `plan_executor` 负责。车端最终 `RuntimeActionResultEvent` 会通过 `ac_fs32/{device_id}/events` 上报为 `action_result`，后端按 `command_id` 更新 `action_result_records` 并通过设备级 WebSocket 广播给前端。

### SLAM 地图 (`/api/maps`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 地图列表 | JWT |
| GET | `/{map_id}` | 地图详情 + Base64 栅格数据 | JWT |
| GET | `/{map_id}/image` | 地图 PNG 图片 | JWT |
| POST | `/{device_id}/sessions` | 创建后端协调的建图会话和算力任务合同 | JWT |
| GET | `/sessions` | 查询建图会话列表 | JWT |
| GET | `/sessions/{session_id}` | 查询建图会话和算力任务状态 | JWT |
| GET | `/compute/jobs` | 查询算力建图任务列表 | JWT |
| POST | `/compute/jobs/{job_id}/progress` | 算力端上报任务进度 | JWT |
| POST | `/compute/jobs/{job_id}/artifacts` | 算力端上报候选地图产物 | JWT |
| GET | `/artifacts` | 查询候选/激活地图产物列表 | JWT |
| POST | `/artifacts/{artifact_id}/activation` | 质量门 + 车端验证 + 用户确认后激活候选地图 | JWT |
| POST | `/artifacts/{artifact_id}/regions` | 算力端上报房间/空间区域建议 | JWT |
| GET | `/artifacts/{artifact_id}/regions` | 查询地图产物区域建议 | JWT |
| POST | `/regions/{region_id}/confirmation` | 用户确认/拒绝区域建议并记录车端接受状态 | JWT |
| POST | `/{device_id}/start` | 启动建图 | JWT |
| POST | `/{device_id}/stop` | 停止建图并保存 | JWT |
| DELETE | `/{map_id}` | 删除地图 | JWT |

建图会话 API 返回 `RobotStreamFrame` 合同，机器人上行帧使用 msgpack，必须包含 `device_id`、`stream`、`timestamp`、`sequence`、`source_mode`、`payload`。当前后端接收 `lidar_scan` 并保留 `odometry`、`imu`、`health`、`camera_frame` 等流的合同字段；生产 UI 必须根据 `source_mode` 标记 real/replay/debug，不得把 replay/debug 当作真实车端数据。

算力端只上报 `queued/running/uploading_artifact/succeeded/failed/cancelled/fallback_local` 任务状态和候选地图产物。候选产物不会自动激活为可导航地图，后续仍需要质量门、车端本地验证和用户确认。激活接口会将同设备旧 active 产物归档，保持单 active map 语义；工程 override 仅限管理员。区域建议同样是候选数据，必须用户确认并由车端接受后才进入 `confirmed` 状态，不能在 `suggested` 状态作为可执行导航目标。

### 遥测分析 (`/api/analytics`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/telemetry` | 查询遥测数据 | JWT |
| GET | `/summary/{device_id}` | 设备遥测摘要 | JWT |
| DELETE | `/cleanup` | 清理旧数据 | Admin |

### 流式数据 (`/api/streams`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/{device_id}/camera/status` | 查询后端相机中继状态 | JWT |
| GET | `/{device_id}/camera/latest` | 获取最新真实 JPEG 帧 | JWT |
| GET | `/{device_id}/camera.mjpg` | 后端中继 MJPEG 流 | JWT |

相机帧来自机器人 msgpack `RobotStreamFrame(stream="camera_frame")`。如果没有真实 JPEG 帧或帧已过期，接口返回 `503`，不会生成占位图或假视频。MJPEG 默认按最新帧中继，目标首版为 640x480/10fps，但实际宽高/FPS 以机器人帧元数据为准。

### 健身互动 (`/api/fitness`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/exercise-types` | 可用运动类型列表 | JWT |
| GET | `/sessions` | 查询训练会话 | JWT |
| POST | `/sessions` | 创建训练会话 | JWT |
| GET | `/stats` | 当前用户聚合统计 | JWT |
| GET | `/stats/{device_id}` | 指定设备统计 | JWT |
| GET | `/leaderboard` | 排行榜 | JWT |

### 智能对话 (`/api/conversation`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | `/chat` | 文字对话 | 无 |
| POST | `/voice` | 语音对话 (Base64 音频) | 无 |
| POST | `/voice/upload` | 语音对话 (文件上传) | JWT |
| GET | `/history/list` | 用户会话列表 | JWT |
| GET | `/history` | 指定会话的对话历史 | JWT |
| GET | `/history/{conversation_id}/actions` | 指定会话的动作受理/失败记录 | JWT |
| DELETE | `/history/{conversation_id}` | 删除指定会话 | JWT |
| DELETE | `/history` | 清空对话历史 | JWT |
| WS | `/ws/{device_id}` | 实时对话 WebSocket（流式 chunk） | Token |

#### 对话 WebSocket 协议

**连接**：`ws://<host>/api/conversation/ws/{device_id}?token={jwt}`

**客户端 → 服务端**：

| type | 字段 | 说明 |
|------|------|------|
| `message` | `content`, `conversation_id?` | 发送文本消息 |
| `ping` | `timestamp?` | 30s app-level 心跳 |
| `subscribe_actions` | — | 订阅 action_result 推送 |

**服务端 → 客户端**：

| type | 字段 | 说明 |
|------|------|------|
| `thinking` | `message` | 正在思考（Typing indicator） |
| `chunk` | `content` | 流式文本片段，逐块拼接 |
| `chunk_replace` | `content` | 替换全部回复文本（如检测到工具调用） |
| `reply` | `reply`, `conversation_id`, `actions[]` | 最终回复 + 动作列表 |
| `action_result` | `command_id`, `op`, `status`, `message` | 实时动作执行结果推送 |
| `subscribed` | `channel` | 已订阅 action_results 通道 |
| `pong` | `timestamp?` | 心跳响应 |
| `error` | `code`, `message`, `error`, `retryable` | 结构化错误消息 |

统一 WebSocket 心跳、空闲超时与前端重连策略见 [`docs/api/WEBSOCKET_PROTOCOL.md`](../docs/api/WEBSOCKET_PROTOCOL.md)。

### 系统管理 (`/api/system`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/status` | 系统状态 (MQTT 连接、版本) | JWT |
| GET | `/performance` | CPU/内存/磁盘/运行时间 | JWT |
| GET | `/modules` | 已加载路由模块列表 | JWT |
| GET | `/hal` | 设备在线状态 + 遥测数据 | JWT |
| GET | `/config` | 系统配置 (MQTT、LLM、用户) | JWT |
| PUT | `/config` | 更新配置 (LLM 设置) | JWT |
| POST | `/shutdown` | 优雅关机 | Admin |

### 管理后台 (`/api/admin`)

> 所有端点均需 Admin 角色。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/dashboard` | 仪表盘统计 |
| **用户管理** | | |
| GET | `/users` | 用户列表 (搜索/角色过滤) |
| GET | `/users/{user_id}` | 用户详情 |
| PUT | `/users/{user_id}` | 更新用户角色/状态 |
| DELETE | `/users/{user_id}` | 删除用户 |
| POST | `/users/{user_id}/reset-password` | 重置用户密码 |
| **教师管理** | | |
| GET | `/teachers` | 教师列表 |
| POST | `/teachers` | 创建教师 |
| PUT | `/teachers/{teacher_id}` | 更新教师信息 |
| POST | `/teachers/{teacher_id}/reset-password` | 重置教师密码 |
| **班级管理** | | |
| GET | `/classes` | 班级列表 |
| POST | `/classes` | 创建班级 |
| PUT | `/classes/{class_id}` | 更新班级信息 |
| GET | `/classes/{class_id}/students` | 班级学生列表 |
| PUT | `/classes/{class_id}/teacher` | 绑定班主任 |
| **学生管理** | | |
| GET | `/students` | 学生列表 (分页) |
| POST | `/students` | 创建学生 |
| POST | `/students/{sid}/transfer` | 转班 |
| POST | `/students/{sid}/toggle-ban` | 禁用/启用学生 |
| **运动类型** | | |
| GET | `/exercise-types` | 运动类型列表 |
| POST | `/exercise-types` | 创建运动类型 |
| PUT | `/exercise-types/{et_id}` | 更新运动类型 |
| **操作日志** | | |
| GET | `/logs` | 管理操作日志 |

### 成就系统 (`/api/achievements`)

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/` | 当前用户已获得成就 | JWT |
| GET | `/available` | 所有可用成就及解锁状态 | JWT |
| POST | `/check` | 触发成就检查并解锁 | JWT |

### 教师端 (`/api/teacher`)

> 需要 Teacher 或 Admin 角色。

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| GET | `/students` | 教师所属班级的学生列表 | Teacher/Admin |
| GET | `/exercise-types` | 可用运动类型 | Teacher/Admin |
| POST | `/tasks` | 创建任务 | Teacher/Admin |
| GET | `/tasks` | 教师任务列表 | Teacher/Admin |
| GET | `/stats` | 班级统计数据 | Teacher/Admin |

### WebSocket 端点

| 路径 | 说明 |
|------|------|
| `/ws` | 通用系统监控广播 |
| `/ws/fitness` | 健身实时数据广播 |
| `/ws/stream/{device_id}` | 机器人 LiDAR/相机等流数据上报 (msgpack RobotStreamFrame) |
| `/ws/monitor/{device_id}` | 前端监控数据推送 |
| `/api/conversation/ws/{device_id}` | 实时对话 WebSocket（流式 chunk + action_result） |

BE-04 统一策略：浏览器侧使用 app-level `ping`/`pong`，默认 30s 心跳、约 60s idle timeout；服务端 idle timeout close code 为 `4408`，认证失败 close code 为 `4000`/`4001`/`4002` 且前端不重连。详见 [`docs/api/WEBSOCKET_PROTOCOL.md`](../docs/api/WEBSOCKET_PROTOCOL.md)。

### 健康检查

| 路径 | 说明 |
|------|------|
| `GET /api/health` | 返回 `{status: "ok", service: "AC_FS32 Control Server", version}` |

---

## 数据库模型

使用 SQLAlchemy 2.0 ORM + Pydantic v2，默认 SQLite (`data/ac_fs32.db`)。

| 表名 | 模型类 | 说明 | 关键字段 |
|------|--------|------|---------|
| `users` | User | 用户认证 | id, username (unique), password_hash, role, is_active, created_at |
| `devices` | Device | 注册设备 | id, device_id (unique), name, platform_type (1=小车, 2=小狗), is_online, last_heartbeat, config_json |
| `telemetry_records` | TelemetryRecord | 遥测数据 | id, device_id (FK), timestamp, battery_mv, cpu_temp, imu_data (JSON), extras |
| `maps` | Map | SLAM 地图 | id, device_id (FK), name, resolution, width, height, grid_data (BLOB), created_at, updated_at |
| `mapping_sessions` | MappingSession | 建图会话 | session_key, status, source_mode, required_streams_json, optional_streams_json, stream_contract_json |
| `compute_mapping_jobs` | ComputeMappingJob | 算力建图任务 | session_id, device_id, status, progress, message, source_mode, trace_id |
| `map_artifacts` | MapArtifact | 候选地图产物 | job_id, session_id, device_id, artifact_uri, checksum, map_version, status, quality_json, metadata_json |
| `map_region_suggestions` | MapRegionSuggestion | 房间/空间区域建议 | artifact_id, session_id, device_id, map_version, suggested_name, confirmed_name, region_type, geometry_json, confidence, status |
| `conversation_messages` | ConversationMessage | 对话记录 | id, user_id (FK), device_id, conversation_id, role, content, created_at |
| `action_result_records` | ActionResultRecord | 后端动作通道受理记录 | command_id, user_id, device_id, conversation_id, action, status, params_json, result_message |
| `exercise_sessions` | ExerciseSession | 运动记录 | id, device_id (FK), user_id (FK), class_name, task_name, exercise_type, duration_sec, rep_count, avg_interval, direction, created_at |
| `teachers` | Teacher | 教师 | id, user_id (FK), name, employee_id, phone, status, created_at |
| `classes` | Class | 班级 | id, name, grade, head_teacher_id (FK), student_count, created_at |
| `students` | Student | 学生 | id, user_id (FK), name, student_id, class_id (FK), parent_name, parent_phone, status, last_active, created_at |
| `exercise_types` | ExerciseType | 运动类型 | id, name, unit, description, status, created_at |
| `admin_logs` | AdminLog | 管理操作日志 | id, operator_id (FK), operator_name, action_type, target, detail, created_at |
| `achievements` | Achievement | 成就记录 | id, user_id (FK), type, title, description, icon, earned_at |
| `tasks` | Task | 教师任务 | id, title, teacher_id (FK), student_id (FK), device_id, exercise_type, target_count, unit, weight, deadline, status, created_at |

**首次启动**：自动创建所有表 + 默认管理员账号 (随机密码输出到日志)。

---

## MQTT 通信

### 订阅主题

| 主题模式 | QoS | Handler | 说明 |
|---------|-----|---------|------|
| `ac_fs32/+/telemetry` | 0 | `handlers/telemetry.py` | 传感器遥测 (电池/温度/IMU) |
| `ac_fs32/+/status` | 1 | `handlers/control.py` | 设备心跳与状态 |
| `ac_fs32/+/events` | 1 | `handlers/events.py` | 设备事件 (错误/状态变更) |
| `ac_fs32/+/fitness` | 1 | `handlers/fitness.py` | 运动追踪事件 |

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
| `CORS_ORIGINS` | `localhost:3000,5173,fs.k1d.tech` | 允许的跨域来源 |

---

## 认证与安全

- **JWT 令牌认证**: 所有需认证接口通过 `Authorization: Bearer <token>` 验证
- **角色权限**: `admin` (全部权限) / `teacher` (教师端) / `operator` (操作权限) / `viewer` (只读，默认)
- **密码加密**: bcrypt 哈希
- **CORS 策略**: 白名单模式
- **安全警告**: 启动时检测默认 SECRET_KEY 并输出警告

---

## Docker

### docker-compose.yml

| 服务 | 镜像 | 端口 | Profile | 说明 |
|------|------|------|---------|------|
| backend | ac_fs32-backend | 8000 | (默认) | FastAPI 后端 |
| mosquitto | eclipse-mosquitto:2 | 1883 | (默认) | MQTT Broker |
| nginx | nginx:alpine | 80 | `with-nginx` | 反向代理 (可选) |
| compute | ac_fs32-compute | — | `with-compute` | SLAM 算力端 Worker (可选) |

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

### Compute Worker (Dockerfile.compute)

独立 SLAM 算力处理容器，轮询 backend 获取排队的建图任务并处理。

```bash
# 启动（需 backend 运行中）
docker compose --profile with-compute up -d

# 环境变量
BACKEND_URL=http://backend:8000   # backend 地址
COMPUTE_TOKEN=<jwt-token>          # JWT 认证 token
POLL_INTERVAL=5                    # 轮询间隔 (秒)
```

**处理流程**:
1. 轮询 `GET /api/maps/compute/jobs?status=queued`
2. 标记为 `running`，调用 SLAM 处理（复用 `src/sub/slam/occupancy_grid.py`）
3. 生成 artifact bundle（`map.png` + `metadata.json` + `checksum.sha256`）
4. 上传至 backend: `POST /api/maps/compute/jobs/{job_id}/artifacts`
5. 标记为 `succeeded`

**关键文件**:
- `scripts/compute_worker.py` — 轮询主循环
- `scripts/compute_slam.py` — SLAM 栅格生成
- `scripts/compute_artifact.py` — artifact bundle 生成与上传

---

## 技术栈

| 组件 | 技术 | 版本 |
|------|------|------|
| Web 框架 | FastAPI | >= 0.115 |
| ASGI 服务器 | Uvicorn | >= 0.34 |
| ORM | SQLAlchemy | >= 2.0 |
| 数据校验 | Pydantic | v2 |
| 认证 | PyJWT + bcrypt | >= 2.8 |
| MQTT | Paho-MQTT | >= 2.0 |
| LLM | OpenAI SDK (兼容) | >= 1.0 |
| 序列化 | msgpack | >= 1.0 |
| 配置 | pydantic-settings | >= 2.0 |
| 运行时 | Python | >= 3.11 |
