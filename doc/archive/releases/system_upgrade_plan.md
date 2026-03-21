# 系统升级计划：通用平台 + 本地AI + 云端通信

> **状态**: Phase 5 开发中  
> **创建**: 2025/01  
> **范围**: 机器人端通信层、服务器后端、统一前端、本地AI语义理解

---

## 1. 问题概述

当前 AC_FS32 的 `backend/` 和 `frontend/` 是 PuppyFit 健身课堂管理系统（小狗专用），需要：

1. **新建通用后端** — 面向车/狗双平台的设备管理、地图建模、远程控制服务器
2. **本地语义理解** — 混合方案：关键词匹配(零开销) + Ollama 本地小模型(0.5B) + 在线 LLM(备选)
3. **MQTT+WS 通信层** — 机器人↔服务器双向通信，地图数据回传后端建模
4. **前端智能对话** — 文字/语音对话，在线 LLM 理解 → 工作流编排 → 下发设备执行
5. **预制指令集** — 车/狗平台标准化指令，语音/文字/前端统一触发
6. **Git Flow 开发** — 所有开发在功能分支进行，合并到 develop

---

## 2. 架构决策

| 决策项 | 选择 | 理由 |
|--------|------|------|
| 后端 | 全新构建，现有 PuppyFit 做参考后删除 | 业务逻辑完全不同 |
| 前端 | 统一 Vue 前端，按平台动态切换组件 | 减少维护成本 |
| 本地 LLM | 混合(关键词→Ollama 0.5B→在线) | RPi5 8GB 限制 |
| 通信 | MQTT(控制/遥测) + WebSocket(流式数据/点云) | 各取所长 |
| 后端部署 | 独立服务器(完整功能) | 地图计算需要算力 |

---

## 3. 通信架构

```
[Robot RPi5]                       [Server]                       [Browser]
+---------------+    MQTT          +----------------+    REST      +-----------+
| mqtt_client   |────────────────→ | MQTT Bridge    |←───────────→ | Vue 前端   |
| (sub/)        |←─────────────────| (telemetry/ctl)|             |            |
|               |                  |                |    WS       |            |
| ws_streamer   |─── WebSocket ──→ | Map Builder    |────────────→ | 地图可视化 |
| (sub/)        |←─ processed map ─| Device Mgmt    |             | 设备控制   |
|               |                  | Auth (JWT)     |             | 数据分析   |
| slam (lite)   |                  | Data Store     |             +-----------+
| ollama        |                  | Analytics      |
+---------------+                  +----------------+
```

### 3.1 MQTT Topic 设计

```
ac_fs32/{device_id}/telemetry    → 遥测(电池/IMU/CPU/RAM)    [QoS 0, 5s 间隔]
ac_fs32/{device_id}/status       → 设备状态(在线/离线/模块)  [QoS 1, retain]
ac_fs32/{device_id}/events       → 系统事件(唤醒/指令/错误)  [QoS 1]
ac_fs32/{device_id}/control      ← 远程控制指令              [QoS 1]
ac_fs32/{device_id}/config       ← 配置更新推送              [QoS 1]
```

### 3.2 MQTT vs WebSocket 分工

| 维度 | MQTT | WebSocket |
|------|------|-----------|
| 消息大小 | 小 (<1KB) | 大 (LiDAR ~50KB/帧, 视频) |
| 用途 | 控制指令、遥测、事件 | 流式数据、点云、实时地图 |
| QoS | 支持 (0/1/2) | 不支持 |
| 延迟 | 中 | 低 |
| Topic 路由 | 天然支持 | 需自定义 |

---

## 4. 实施方案

分 5 个阶段、16 个任务模块：

### Phase 1: 机器人端 — 通信层 + 本地 AI

#### T1: MQTT 客户端子模块 ✅

**状态**: 已完成

**目标**: 机器人通过 MQTT 与服务器通信

**新建文件**:
- `src/sub/mqtt_client/__init__.py` — MqttClientModule(SubModule)
  - 连接配置化(broker 地址/端口/TLS/auth)
  - 自动重连、心跳(30s)
  - 发布：设备状态、传感器遥测、系统事件
  - 订阅：远程控制指令、配置更新
  - 将收到的 MQTT 消息转为 EventBus 事件
- `src/sub/mqtt_client/events.py` — MqttConnectedEvent, MqttDisconnectedEvent, RemoteCommandEvent
- `src/sub/mqtt_client/states.py` — mqtt.connected, mqtt.broker_url, mqtt.device_id
- `config/mqtt_client.json` — broker 配置、topic 模板、QoS 设置

**依赖**: `paho-mqtt>=2.0.0`

#### T2: WebSocket 流数据客户端 ✅

**状态**: 已完成

**目标**: 高带宽数据(LiDAR 扫描/视频帧)传输到后端

**新建文件**:
- `src/sub/ws_streamer/__init__.py` — WsStreamerModule(SubModule)
  - 连接后端 WS 服务器
  - 订阅 LidarScanEvent → 压缩(msgpack) → 发送
  - 可选：订阅视频流 → 降采样 → 发送
  - 接收后端处理结果(地图更新) → 存入 DataBuffer
  - 自动重连、背压控制(队列满时丢弃旧帧)
- `src/sub/ws_streamer/events.py` — StreamConnectedEvent, MapReceivedEvent
- `src/sub/ws_streamer/states.py` — ws_streamer.connected, ws_streamer.server_url
- `config/ws_streamer.json` — server_url, stream_types, max_fps

**依赖**: `websocket-client>=1.7.0`, `msgpack>=1.0.0`

#### T3: SLAM 精简模式 ✅

**状态**: 已完成

**目标**: SLAM 支持本地/远程/混合三种模式

**修改文件**:
- `src/sub/slam/__init__.py` — 新增 mode 配置:
  - `local`: 完全本地处理(现有逻辑不变)
  - `remote`: 只采集原始数据，通过 ws_streamer 发送到后端，接收处理后的地图
  - `hybrid`: 本地做简单占据栅格(降分辨率)，后端做精细建模
- `config/slam.json` 新增字段:
  ```json
  {
    "mode": "remote",
    "remote": {
      "send_raw_scans": true,
      "receive_processed_map": true,
      "local_preview_resolution": 0.2
    }
  }
  ```

#### T4: Ollama LLM Provider ✅

**状态**: 已完成

**目标**: 本地运行小型 LLM 进行语义理解

**新建文件**:
- `src/sub/llm_service/providers/ollama_provider.py` — OllamaProvider
  - HTTP API 连接本地 Ollama 实例(http://localhost:11434)
  - 默认模型: qwen2.5:0.5b (Q4 量化, ~500MB RAM)
  - 可选: qwen2.5:1.5b (需 1.2GB RAM)
  - 超时处理(10s)、失败自动 fallback 到在线 provider
  - 支持流式输出

**修改文件**:
- `config/llm_service.json` 新增 ollama provider 配置
- `src/sub/llm_service/__init__.py` — 注册 OllamaProvider

**依赖**: `ollama>=0.4.0`

#### T5: 混合语义理解策略 ✅

**状态**: 已完成

**目标**: 三级语义理解 — 关键词(零开销) → Ollama(本地) → 在线 LLM

**修改文件**:
- `src/sub/llm_agent/__init__.py` — 新增 `_hybrid_understand()` 方法:
  - Level 1: 关键词/正则匹配 — 覆盖 90% 日常指令，零延迟
  - Level 2: Ollama 本地小模型 — 需上下文理解(2-5s 延迟)
  - Level 3: 在线 LLM — 复杂对话(需网络)
- `src/sub/llm_agent/keyword_matcher.py` — 关键词匹配引擎(新建)
  - 从 config 加载 keyword→action 映射
  - 支持正则、同义词、模糊匹配
  - 覆盖常用指令: 前进/后退/左转/右转/停止/跟随/避障/校准等

**修改配置**:
- `config/llm_agent.json` 新增 understanding_strategy 字段

---

### Phase 2: 服务器端后端 (全新构建)

#### T6: 后端项目骨架 ✅

**状态**: 已完成

**目标**: FastAPI 后端，完整功能，部署在服务器

**新建项目结构**:
```
backend/
├── main.py                     # FastAPI 入口
├── config.py                   # Settings (环境变量/数据库/MQTT)
├── requirements.txt            # 独立依赖
├── Dockerfile                  # 后端容器
├── docker-compose.yml          # 后端 + MQTT Broker + 数据库
├── auth/                       # JWT 认证
│   ├── jwt_handler.py
│   ├── models.py               # User ORM
│   ├── schemas.py              # Pydantic
│   └── router.py               # /api/auth/
├── devices/                    # 设备管理
│   ├── models.py               # Device ORM
│   ├── manager.py              # 设备注册/心跳/在线检测
│   ├── schemas.py
│   └── router.py               # /api/devices/
├── mqtt_bridge/                # MQTT 桥接
│   ├── client.py               # 连接 Broker
│   ├── topic_router.py         # Topic → Handler 路由
│   └── handlers/
│       ├── telemetry.py        # 遥测数据 → DB
│       ├── control.py          # 前端控制 → MQTT → 机器人
│       └── events.py           # 系统事件处理
├── mapping/                    # 地图建模
│   ├── slam_processor.py       # 占据栅格 SLAM
│   ├── map_store.py            # 地图持久化
│   ├── schemas.py
│   └── router.py               # /api/maps/
├── streaming/                  # WebSocket 流服务
│   ├── ws_server.py            # WS 连接管理(多设备)
│   ├── lidar_receiver.py       # 接收 LiDAR 数据
│   └── map_broadcaster.py      # 推送处理后地图
├── control/                    # 远程控制
│   ├── command_builder.py      # 构建控制指令
│   ├── schemas.py
│   └── router.py               # /api/control/
├── analytics/                  # 数据分析
│   ├── telemetry_store.py      # 遥测数据时序存储
│   ├── schemas.py
│   └── router.py               # /api/analytics/
├── database/
│   ├── models.py               # 所有 ORM 模型
│   ├── session.py              # SQLAlchemy 会话
│   └── init_db.py              # 建表脚本
└── schemas/                    # 共享 Pydantic 模型
    ├── device.py
    ├── telemetry.py
    ├── map.py
    └── control.py
```

#### T7: 后端核心实现 ✅

**状态**: 已完成

- FastAPI 骨架(main.py + CORS + lifespan)
- 数据库(SQLAlchemy + SQLite，ORM 模型: User, Device, TelemetryRecord, Map)
- JWT 认证(注册/登录/token 刷新/权限中间件)
- 设备管理(注册/心跳超时检测/在线状态/平台类型区分)
- MQTT 桥接(连接 broker，遥测→DB，控制→MQTT)
- WebSocket 流服务(接收 LiDAR 扫描，多设备管理)
- 地图建模(占据栅格 SLAM 处理→存储→推送)
- 远程控制(前端→REST→MQTT→机器人)
- 遥测数据存储+查询(时间范围、设备过滤)

#### T8: 后端 API 端点 ✅

**状态**: 已完成

```
POST   /api/auth/register                → 用户注册
POST   /api/auth/login                   → 登录获取 JWT
POST   /api/auth/refresh                 → 刷新令牌

GET    /api/devices/                     → 设备列表
GET    /api/devices/{id}                 → 设备详情
POST   /api/devices/register             → 设备注册
DELETE /api/devices/{id}                 → 删除设备

POST   /api/control/{device_id}/command  → 发送控制指令
GET    /api/control/{device_id}/status   → 获取最新状态

GET    /api/maps/                        → 地图列表
GET    /api/maps/{id}                    → 获取地图数据
GET    /api/maps/{id}/image              → 获取地图图片
POST   /api/maps/{device_id}/start       → 开始建图
POST   /api/maps/{device_id}/stop        → 停止建图

GET    /api/analytics/telemetry          → 遥测查询
GET    /api/analytics/summary/{device_id}→ 设备摘要

WS     /ws/stream/{device_id}            ← 接收机器人流数据
WS     /ws/monitor/{device_id}           → 推送实时数据给前端
```

#### T8.5: 后端对话引擎 ✅

**状态**: 已完成

> 详见 [frontend_conversation.md](frontend_conversation.md)

新增 `backend/conversation/` 模块：
- `engine.py` — 对话引擎（意图分类、上下文管理）
- `llm_client.py` — 在线 LLM 调用（OpenAI 兼容 API）
- `workflow_planner.py` — 工作流编排（多步骤任务拆解与执行）
- `command_builder.py` — 意图 → MQTT 指令转换
- `router.py` — 对话 API 端点（文字/语音/流式）

API 端点：
```
POST   /api/conversation/chat           → 文字对话 (SSE 流式)
POST   /api/conversation/voice          → 语音对话 (音频→文字回复)
POST   /api/conversation/voice/stream   → 语音对话 (音频→音频回复)
GET    /api/conversation/history         → 对话历史
WS     /ws/conversation/{device_id}      → 实时对话 WebSocket
```

---

### Phase 3: 统一前端

#### T9: 前端重构 ✅

**状态**: 已完成

**目标**: 平台无关的统一 Vue 控制台

**保留框架**: Vue 3 + Vite + Element-Plus + Pinia

**重构结构**:
```
frontend/src/
├── api/                        # API 客户端
│   ├── auth.js
│   ├── devices.js
│   ├── control.js
│   ├── maps.js
│   ├── analytics.js
│   └── conversation.js         # 对话 API
├── components/
│   ├── common/                 # 通用组件
│   │   ├── DeviceCard.vue
│   │   ├── StatusBadge.vue
│   │   └── TelemetryChart.vue
│   ├── car/                    # 小车专用
│   │   ├── CarJoystick.vue
│   │   └── CarStatus.vue
│   ├── dog/                    # 小狗专用
│   │   ├── DogActions.vue
│   │   ├── DogGait.vue
│   │   └── DogStatus.vue
│   └── map/                    # 地图组件
│       ├── GridMap.vue
│       └── PathOverlay.vue
├── views/
│   ├── Login.vue
│   ├── Dashboard.vue
│   ├── DeviceDetail.vue
│   ├── MapView.vue
│   ├── RemoteControl.vue
│   ├── Analytics.vue
│   └── Settings.vue
├── stores/
│   ├── auth.js
│   ├── devices.js
│   └── websocket.js
└── router/index.js
```

#### T10: 前端核心页面 ✅

**状态**: 已完成

- 登录页(JWT 认证)
- 仪表盘(设备卡片列表 + 关键指标)
- 设备详情(平台自适应: car → 摇杆控制, dog → 动作面板)
- 地图页(Canvas 栅格渲染 + WS 实时更新)
- 遥控页(虚拟摇杆/方向键 → REST → MQTT → 机器人)
- 数据分析(echarts 遥测历史图表)
- 系统设置(配置管理)

#### T15: 前端智能对话 ✅

**状态**: 已完成

> 详见 [frontend_conversation.md](frontend_conversation.md)

**新增组件**:
- `ChatPanel.vue` — 对话主面板（消息列表 + 输入框 + 流式渲染）
- `ChatMessage.vue` — 单条消息组件（用户/AI/系统，支持 Markdown）
- `VoiceButton.vue` — 语音录制按钮（Web Audio API + MediaRecorder）
- `WorkflowProgress.vue` — 工作流执行进度展示
- `QuickCommands.vue` — 快捷命令面板（预制指令一键发送）
- `DeviceSelector.vue` — 目标设备选择器

**对话模式**:
- 问答模式: 查询设备状态、系统信息
- 指令模式: 下达命令 → LLM 解析 → 执行
- 工作流模式: 复杂任务 → LLM 编排多步骤 → 逐步执行 + 实时反馈

**语音流程**:
```
浏览器录音 → 后端 ASR → LLM 处理 → 意图分类
                                       ├→ 查询: 文字回复 (+ 可选 TTS)
                                       ├→ 指令: MQTT 下发 → 反馈
                                       └→ 工作流: 编排 → 逐步执行 → 进度推送
```

#### T16: 预制指令集 ✅

**状态**: 已完成

> 详见 [preset_commands.md](preset_commands.md)

- 定义 40+ 标准化预制指令（通用 + 车专用 + 狗专用）
- 每条指令包含: ID、语音触发词、映射事件、参数定义、平台范围
- 更新 `config/llm_agent.json` 的 `action_registry`
- 更新 `src/sub/llm_agent/keyword_matcher.py` 关键词匹配表
- 前端 `QuickCommands.vue` 从配置加载指令面板
- 生成预制指令文档 (`doc/PRESET_COMMANDS.md`)

---

### Phase 4: 清理 + 文档 + 集成

#### T11: 清理旧代码 ✅

**状态**: 已完成

- 将旧 `backend/` 移入 `bak/backend_puppyfit/`
- 将旧 `frontend/` 移入 `bak/frontend_puppyfit/`
- 清理 pyproject.toml 中不再需要的依赖
- 更新 .gitignore

#### T12: 文档更新 ✅

**状态**: 完成

- `doc/ARCHITECTURE.md` — 新增通信架构章节(MQTT+WS)、混合语义理解流程图
- `doc/CONFIGURATION.md` — mqtt_client.json/ws_streamer.json/ollama 配置说明
- 新建 `doc/DEPLOYMENT.md` — 完整部署指南(机器人端+服务器端)
- 新建 `doc/PRESET_COMMANDS.md` — 预制指令参考文档（从 config 自动生成）
- 新建 `backend/README.md` — 后端 API 文档
- 更新 `README.md` — 更新架构说明
- 新增 draw.io 图表(通信架构、混合语义、后端结构、对话引擎流程)
- `doc/idea/` 下所有功能规范文档保持同步更新
- 每个版本的变更写入 `CHANGELOG`

#### T13: Docker 更新 ✅

**状态**: 完成

- 更新根目录 docker-compose.yml (机器人端)
- 新建 backend/docker-compose.yml (Mosquitto + 后端 + 可选 PostgreSQL)
- 新建 backend/Dockerfile
- 更新根目录 Dockerfile (增加 MQTT 依赖)

#### T14: Git 提交

- 分阶段提交，每个 Phase 一次

---

## 5. 依赖变更

### pyproject.toml (机器人端新增)

```toml
paho-mqtt>=2.0.0         # MQTT 客户端
ollama>=0.4.0             # Ollama Python SDK
websocket-client>=1.7.0   # WS 客户端(流数据)
msgpack>=1.0.0            # 高效序列化(LiDAR 压缩)
```

### backend/requirements.txt (服务器端，全新)

```
fastapi>=0.115.0
uvicorn>=0.34.0
sqlalchemy>=2.0.0
paho-mqtt>=2.0.0
pyjwt>=2.8.0
bcrypt>=4.1.0
websockets>=12.0
numpy>=1.24.0
msgpack>=1.0.0
python-multipart>=0.0.6
pydantic>=2.0.0
python-dotenv>=1.0.0
```

---

## 6. RPi5 内存预算 (8GB)

| 组件 | 估计占用 |
|------|----------|
| 系统 + Python 运行时 | ~1.2GB |
| Whisper ASR (base) | ~500MB |
| Piper TTS | ~200MB |
| YOLO (nano) | ~400MB |
| Ollama (qwen2.5:0.5b Q4) | ~500MB |
| OpenCV / MediaPipe | ~500MB |
| MQTT / WS 客户端 | ~50MB |
| **总计** | **~3.35GB** |
| **剩余可用** | **~4.65GB** |

---

## 7. 依赖关系

```
T1 (MQTT 客户端) ──────────────────────────────────────┐
T2 (WS 流客户端) → T3 (SLAM 精简) ────────────────────┤
T4 (Ollama Provider) → T5 (混合语义) ─────────────────┤
T6 (后端骨架) → T7 (后端核心) → T8 (API 端点) ────────┤
                                                       ├→ T11 (清理)
T9 (前端重构) → T10 (前端页面) ────────────────────────┤   ├→ T12 (文档)
                                                           ├→ T13 (Docker)
                                                           └→ T14 (提交)
```

---

## 8. 注意事项

1. **MQTT vs WebSocket 分工**:
   - MQTT: 小消息(<1KB)、控制指令、遥测，QoS 保证，天然 topic 路由
   - WebSocket: 大数据流(LiDAR 扫描 ~50KB/帧、视频)，低延迟

2. **地图建模分工**:
   - 机器人端: 只做原始数据采集(LiDAR 扫描 + 里程计) + 可选本地简单栅格
   - 服务器端: 完整 SLAM 处理、地图优化、路径规划、存储

3. **混合语义理解**:
   - Level 1 关键词: 覆盖 90% 日常指令，零延迟
   - Level 2 Ollama: 需上下文理解(2-5s 延迟)
   - Level 3 在线 LLM: 复杂对话(需网络)

4. **后端部署**: 独立服务器，不在 RPi5 上运行

---

### Phase 5: 健身互动系统 (v1.4.0)

> 详见 [v1_4_0_fitness_system.md](v1_4_0_fitness_system.md)

#### T17: 仰卧起坐计数子模块 🔧

**状态**: 开发中

**目标**: 基于 MoveNet 姿态检测的仰卧起坐自动计数

**新建文件**:
- `src/sub/situp_counter/__init__.py` — SitupCounter(SubModule)
  - 订阅 SitupStartEvent / ExerciseStopEvent
  - MoveNet Lightning TFLite 推理（aarch64 兼容）
  - 肩-髋坐标差 + cos角度阈值 + 3帧去抖状态机
  - 自动检测人体朝向（左/右）
  - 60s 倒计时 + TTS 鼓励播报
  - 完成后发布 SitupSessionEndEvent → MQTT 上报
- `src/sub/situp_counter/events.py` — SitupStartEvent, ExerciseStopEvent, SitupSessionEndEvent
- `src/sub/situp_counter/states.py` — situp_counter.is_running, situp_counter.count 等
- `src/sub/situp_counter/counter_engine.py` — 计数引擎（状态机 + 角度检测）
- `src/sub/situp_counter/exercise_base.py` — ExerciseEngine 抽象基类（预留扩展）
- `config/situp_counter.json` — 角度阈值、去抖帧数、倒计时时长

#### T18: 后端健身数据模块 📋

**状态**: 计划中

**目标**: 健身数据存储与查询 API

**新建文件**:
- `backend/fitness/models.py` — ExerciseSession ORM 模型
- `backend/fitness/schemas.py` — Pydantic 模型
- `backend/fitness/router.py` — REST API 端点
  - GET /api/fitness/sessions — 运动记录列表
  - GET /api/fitness/stats — 统计数据
  - GET /api/fitness/leaderboard — 排行榜
- `backend/fitness/mqtt_handler.py` — MQTT 数据接收 (ac_fs32/+/fitness)

**修改文件**:
- `backend/main.py` — 注册 fitness router
- `backend/conversation/engine.py` — 对话系统集成运动记录查询
