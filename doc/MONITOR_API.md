# MonitorAPI 接口文档

> 嵌入式实时监控服务 — REST + WebSocket 双通道

**版本**: 6.1.0
**端口**: 9090 (可通过 `config/system.json` 配置)
**绑定**: 127.0.0.1 (可配置)

MonitorAPI 是运行在机器人端的嵌入式监控服务，基于 FastAPI 提供 REST API 和 WebSocket 实时推送，用于系统调试、事件追踪、模块管理和硬件状态查看。

---

## 目录

- [快速开始](#快速开始)
- [认证与安全](#认证与安全)
- [REST API — 只读端点](#rest-api--只读端点)
- [REST API — 写操作端点](#rest-api--写操作端点)
- [WebSocket 端点](#websocket-端点)
- [静态文件服务](#静态文件服务)
- [配置参考](#配置参考)
- [错误码](#错误码)

---

## 快速开始

MonitorAPI 随主程序启动 (需在 `config/system.json` 中启用):

```json
{
  "monitor": {
    "enabled": true,
    "host": "127.0.0.1",
    "port": 9090,
    "api_key": ""
  }
}
```

启动后访问:
- **Web 控制面板**: `http://127.0.0.1:9090/`
- **API 根路径**: `http://127.0.0.1:9090/api/`

---

## 认证与安全

### API Key 认证

POST 请求和 WebSocket 写操作需要认证 (当配置了 `api_key` 时):

```bash
# HTTP Header
Authorization: Bearer <api_key>

# 或 URL 参数 (调试用)
GET /api/event?key=<api_key>
```

GET 请求无需认证。

### 速率限制

POST 端点启用令牌桶限流:
- **速率**: 10 请求/秒
- **突发容量**: 20 令牌
- **粒度**: 按客户端 IP

### 输入限制

| 限制项 | 值 |
|--------|-----|
| event_type 最大长度 | 100 字符 |
| params 最大体积 | 10 KB |
| WebSocket 消息大小 | 64 KB |
| 事件历史容量 | 最近 50 条 |

### CORS

启用全域 CORS (允许所有来源)，适用于嵌入式调试场景。

---

## REST API — 只读端点

所有 GET 端点无需认证，返回 JSON 格式。

### GET /api/status

系统全局概览。

**响应**:
```json
{
  "type": "system_data",
  "timestamp": 1700000000.0,
  "event_subscribers": {"EventType": ["handler1", "handler2"]},
  "states": {"key": "value"},
  "databuffer": {"total_count": 0, "items": []},
  "streams": {"channel_name": {"subscribers": 1, "queue_size": 0}},
  "event_history": [{"timestamp": 1700000000.0, "type": "SystemStartedEvent", "source": "MainController"}],
  "performance": {"cpu_percent": 15.2, "memory_percent": 42.1, "uptime_seconds": 3600}
}
```

---

### GET /api/states

所有系统状态键值对。

**响应**:
```json
{
  "chassis.current_linear_speed": 0.0,
  "system.platform_type": 1,
  "wakeup_word.is_listening": true
}
```

---

### GET /api/events

事件历史记录 (最近 50 条，按时间倒序)。

**响应**:
```json
{
  "events": [
    {
      "timestamp": 1700000000.0,
      "type": "SystemStartedEvent",
      "source": "MainController",
      "event_id": "uuid-string",
      "data": {}
    }
  ]
}
```

---

### GET /api/subscribers

事件订阅关系图 (事件类型 → 处理器列表)。

**响应**:
```json
{
  "SystemStartedEvent": ["ChassisController._on_system_started", "Logger._on_system_started"],
  "ChassisMoveEvent": ["ChassisController._on_chassis_move"]
}
```

---

### GET /api/subscribers_by_module

按模块分组的事件订阅关系。

**响应**:
```json
{
  "ChassisController": {
    "subscribed_events": ["SystemStartedEvent", "ChassisMoveEvent"],
    "handler_count": 2
  }
}
```

---

### GET /api/databuffer

DataBuffer 状态 (存储的数据块列表)。

**响应**:
```json
{
  "total_count": 1,
  "items": [
    {"id": "frame_001", "metadata": {"source": "camera", "format": "jpg"}, "size_bytes": 12345}
  ]
}
```

---

### GET /api/streams

StreamChannel 统计信息。

**响应**:
```json
{
  "audio_input": {"subscribers": 2, "queue_size": 0, "max_size": 100},
  "audio_output": {"subscribers": 1, "queue_size": 0, "max_size": 100}
}
```

---

### GET /api/performance

系统性能指标 (需要 psutil)。

**响应**:
```json
{
  "cpu_percent": 15.2,
  "memory_percent": 42.1,
  "uptime_seconds": 3600,
  "memory": {
    "total_mb": 8192,
    "used_mb": 3440,
    "available_mb": 4752
  }
}
```

---

### GET /api/modules

子模块列表与运行状态。

**响应**:
```json
{
  "modules": {
    "ChassisController": {"running": true, "class": "ChassisController"},
    "VoiceRecognition": {"running": true, "class": "VoiceRecognition"}
  },
  "disabled": ["SlamModule"]
}
```

---

### GET /api/event_types

所有已注册事件类型及其字段定义 (30 秒缓存)。

**响应**:
```json
{
  "event_types": [
    {
      "name": "ChassisMoveEvent",
      "module": "sub.controller.events",
      "fields": [
        {"name": "linear_speed", "type": "float", "default": 0.0},
        {"name": "angular_speed", "type": "float", "default": 0.0}
      ],
      "has_subscribers": true
    }
  ]
}
```

---

### GET /api/event_flow

模块级事件订阅拓扑图数据 (用于可视化)。

**响应**:
```json
{
  "nodes": ["ChassisController", "VoiceRecognition", "WakeupWord"],
  "edges": [
    {"from": "WakeupWord", "to": "VoiceRecognition", "event": "WakeupDetectedEvent"}
  ]
}
```

---

### GET /api/hal

HAL 硬件设备状态。

**响应**:
```json
{
  "devices": {
    "camera": {"type": "VideoDevice", "available": true, "info": "USB Camera 0"},
    "microphone": {"type": "AudioInputDevice", "available": true, "info": "default"},
    "speaker": {"type": "AudioOutputDevice", "available": true, "info": "default"},
    "motor_driver": {"type": "MotorDriver", "available": false, "error": "COM port not found"}
  }
}
```

---

### GET /api/configs

配置文件列表与内容摘要。

**响应**:
```json
{
  "configs": {
    "system.json": {"config_version": "1.0", "keys": ["platform", "monitor", "logging"]},
    "chassis.json": {"config_version": "1.0", "keys": ["max_speed", "wheelbase"]}
  }
}
```

---

### GET /api/models

已注册 AI 模型信息。

**响应**:
```json
{
  "models": {
    "model_whisper": {"supported_sizes": ["tiny", "base", "small"], "default_size": "base"},
    "model_piper": {"supported_sizes": ["zh_CN-huayan-medium"], "default_size": "zh_CN-huayan-medium"}
  }
}
```

---

### GET /api/workflows

所有注册的工作流定义。

**响应**:
```json
{
  "workflows": [
    {"id": "follow_me", "name": "跟随模式", "steps": 5, "description": "启动跟随目标的工作流"}
  ]
}
```

---

### GET /api/workflows/running

当前正在运行的工作流状态。

**响应**:
```json
{
  "running": true,
  "workflow_id": "follow_me",
  "current_step": 3,
  "total_steps": 5,
  "started_at": 1700000000.0
}
```

---

### GET /api/workflows/{workflow_id}

指定工作流的详细信息。

**路径参数**:
- `workflow_id` — 工作流 ID

**响应**:
```json
{
  "id": "follow_me",
  "name": "跟随模式",
  "steps": [
    {"index": 0, "action": "detect_target", "params": {}},
    {"index": 1, "action": "track_target", "params": {"timeout": 30}}
  ]
}
```

---

### GET /api/event_statistics

事件统计数据 (计数、类型分布、错误率)。

**响应**:
```json
{
  "total_events": 1234,
  "error_count": 5,
  "event_type_counts": {
    "SystemStartedEvent": 1,
    "ChassisMoveEvent": 500,
    "FatalSubsystemErrorEvent": 5
  },
  "top_events": [
    {"type": "ChassisMoveEvent", "count": 500}
  ]
}
```

---

### GET /api/export/events

导出事件历史为 JSON 文件。

**查询参数**:
- `limit` — 最大条数 (默认 1000)

**响应**: JSON 文件下载 (`Content-Disposition: attachment`)

---

### GET /api/export/state

导出所有状态键值对为 JSON 文件。

**响应**: JSON 文件下载 (`Content-Disposition: attachment`)

---

## REST API — 写操作端点

POST 端点需要认证 (api_key) 和速率限制。

### POST /api/event

手动发布事件到 EventBus。

**请求**:
```json
{
  "event_type": "ChassisMoveEvent",
  "params": {
    "linear_speed": 0.5,
    "angular_speed": 0.0
  }
}
```

**响应** (成功):
```json
{
  "status": "ok",
  "event_type": "ChassisMoveEvent"
}
```

**响应** (失败):
```json
{
  "error": "Unknown event type: InvalidEvent"
}
```

**限制**:
- `event_type` 最长 100 字符
- `params` 序列化后最大 10 KB

---

### POST /api/module/{action}/{module_name}

控制子模块 (启动/停止/重载)。

**路径参数**:
- `action` — `start` | `stop` | `reload`
- `module_name` — 子模块名称

**响应** (成功):
```json
{
  "status": "ok",
  "action": "reload",
  "module": "VoiceRecognition"
}
```

---

### POST /api/workflows/{workflow_id}/execute

执行指定工作流。

**路径参数**:
- `workflow_id` — 工作流 ID

**响应**:
```json
{
  "status": "ok",
  "workflow_id": "follow_me",
  "message": "Workflow started"
}
```

---

### POST /api/workflows/abort

中止当前运行的工作流。

**响应**:
```json
{
  "status": "ok",
  "message": "Workflow aborted"
}
```

---

### POST /api/system/shutdown

执行系统优雅关闭。需要 API Key 认证。

**响应** (成功):
```json
{
  "status": "ok",
  "message": "System shutting down"
}
```

**响应** (未认证):
```json
{
  "error": "AUTH_REQUIRED",
  "message": "API key required"
}
```

---

## WebSocket 端点

### WS /ws

主监控 WebSocket 通道，提供实时事件推送和双向通信。

#### 连接流程

```
客户端 ──── WebSocket CONNECT ────→ 服务端
客户端 ←── welcome 消息 ──────────── 服务端
客户端 ←── system_data (定时推送) ── 服务端
客户端 ←── event (实时事件) ──────── 服务端
客户端 ←── ping (30s 心跳) ──────── 服务端
客户端 ──── pong 响应 ────────────→ 服务端
```

#### Welcome 消息

```json
{
  "type": "welcome",
  "message": "Connected to AC_FS32 Monitor",
  "timestamp": 1700000000.0,
  "auth_required": false
}
```

#### 服务端推送消息类型

| type | 说明 | 频率 |
|------|------|------|
| `system_data` | 系统全局状态 | 定时 (1s) |
| `event` | 实时事件 | 事件触发时 |
| `ping` | 心跳检测 | 30s |
| `command_result` | 命令执行结果 | 命令响应时 |
| `error` | 错误通知 | 错误发生时 |

#### 客户端命令

**心跳响应**:
```json
{"command": "pong"}
```

**发布事件**:
```json
{
  "command": "publish_event",
  "event_type": "ChassisMoveEvent",
  "params": {"linear_speed": 0.5}
}
```

**控制模块**:
```json
{
  "command": "module_action",
  "action": "reload",
  "module_name": "VoiceRecognition"
}
```

---

### WS /ws/fitness

健身追踪 WebSocket 通道。

**客户端命令**:
```json
{"command": "start_exercise", "duration": 60}
{"command": "stop_exercise"}
```

**服务端推送**:
```json
{"type": "fitness_update", "data": {"rep_count": 15, "elapsed": 30}}
```

---

## 静态文件服务

| 路径 | 说明 |
|------|------|
| `GET /` | Web 控制面板入口 (`src/web/index.html`) |
| `GET /static/*` | 静态资源 (`src/web/` 目录) |

> **注意**: `src/web/` 目录在当前代码库中已被移除，静态文件服务在该目录不存在时自动禁用。Web 控制面板现由独立的 `frontend/` 应用提供。

---

## 配置参考

`config/system.json` 中 `monitor` 段:

```json
{
  "monitor": {
    "enabled": true,
    "host": "127.0.0.1",
    "port": 9090,
    "api_key": "",
    "rate_limit": {
      "requests_per_second": 10,
      "burst": 20
    },
    "ws_message_size_limit": 65536,
    "ws_ping_interval": 30,
    "event_history_size": 50
  }
}
```

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `enabled` | bool | `true` | 启用监控服务 |
| `host` | str | `"127.0.0.1"` | 绑定地址 |
| `port` | int | `9090` | 监听端口 |
| `api_key` | str | `""` | API 密钥 (空=不验证) |
| `rate_limit.requests_per_second` | int | `10` | POST 请求速率限制 |
| `rate_limit.burst` | int | `20` | 令牌桶突发容量 |
| `ws_message_size_limit` | int | `65536` | WebSocket 消息大小限制 (字节) |
| `ws_ping_interval` | int | `30` | 心跳间隔 (秒) |
| `event_history_size` | int | `50` | 事件历史保留条数 |

---

## 错误码

WebSocket 错误消息格式:

```json
{
  "type": "error",
  "code": "ERROR_CODE",
  "message": "错误描述"
}
```

| 错误码 | 说明 |
|--------|------|
| `AUTH_REQUIRED` | 需要认证 |
| `AUTH_FAILED` | 认证失败 |
| `RATE_LIMITED` | 请求过于频繁 |
| `INVALID_EVENT_TYPE` | 未知事件类型 |
| `INVALID_PARAMS` | 参数格式错误 |
| `PARAMS_TOO_LARGE` | 参数超过大小限制 |
| `MODULE_NOT_FOUND` | 子模块不存在 |
| `INTERNAL_ERROR` | 内部错误 |
