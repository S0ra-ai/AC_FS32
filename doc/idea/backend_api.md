# AC_FS32 后端 API 文档

> **后端服务**: FastAPI + SQLAlchemy + JWT  
> **默认端口**: 8000  
> **数据库**: SQLite (`data/ac_fs32.db`)  
> **MQTT Broker**: Mosquitto (默认 localhost:1883)

---

## 目录

1. [认证 API](#1-认证-api)
2. [设备管理 API](#2-设备管理-api)
3. [远程控制 API](#3-远程控制-api)
4. [地图 API](#4-地图-api)
5. [数据分析 API](#5-数据分析-api)
6. [对话 API](#6-对话-api)
7. [WebSocket 端点](#7-websocket-端点)
8. [系统端点](#8-系统端点)
9. [数据模型](#9-数据模型)
10. [认证机制](#10-认证机制)
11. [错误码](#11-错误码)

---

## 1. 认证 API

前缀: `/api/auth`

### POST `/api/auth/register` — 用户注册

创建新用户账号，返回 JWT 令牌。

**请求体**:
```json
{
    "username": "admin",
    "password": "secure_password",
    "role": "admin"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `username` | string | ✅ | 用户名 (唯一) |
| `password` | string | ✅ | 密码 |
| `role` | string | ❌ | 角色: `admin` / `operator` / `viewer`，默认 `viewer` |

**响应** `200`:
```json
{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 86400
}
```

**错误** `400`: 用户名已存在

---

### POST `/api/auth/login` — 用户登录

验证用户凭据，返回 JWT 令牌。

**请求体**:
```json
{
    "username": "admin",
    "password": "secure_password"
}
```

**响应** `200`:
```json
{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 86400
}
```

**错误** `401`: 用户名或密码错误

---

### POST `/api/auth/refresh` — 刷新令牌

🔒 **需要认证**

刷新当前用户的 JWT 令牌。

**请求头**: `Authorization: Bearer {token}`

**响应** `200`:
```json
{
    "access_token": "eyJhbGciOiJIUzI1NiIs...(新令牌)",
    "token_type": "bearer",
    "expires_in": 86400
}
```

---

### GET `/api/auth/me` — 获取当前用户

🔒 **需要认证**

返回当前认证用户的详细信息。

**响应** `200`:
```json
{
    "id": "uuid-string",
    "username": "admin",
    "role": "admin",
    "created_at": "2025-01-01T00:00:00Z"
}
```

---

## 2. 设备管理 API

前缀: `/api/devices`

🔒 所有端点需要认证

### GET `/api/devices/` — 设备列表

获取所有已注册设备。

**响应** `200`:
```json
[
    {
        "id": "uuid-string",
        "device_id": "robot_001",
        "name": "客厅小车",
        "platform_type": 1,
        "is_online": true,
        "last_heartbeat": "2025-01-01T12:00:00Z",
        "created_at": "2025-01-01T00:00:00Z"
    }
]
```

---

### GET `/api/devices/{device_id}` — 设备详情

获取指定设备的详细信息。

**路径参数**: `device_id` — 设备标识符

**响应** `200`:
```json
{
    "id": "uuid-string",
    "device_id": "robot_001",
    "name": "客厅小车",
    "platform_type": 1,
    "is_online": true,
    "last_heartbeat": "2025-01-01T12:00:00Z",
    "config_json": "{...}",
    "created_at": "2025-01-01T00:00:00Z"
}
```

**错误** `404`: 设备不存在

---

### POST `/api/devices/register` — 注册设备

注册新的机器人设备。

**请求体**:
```json
{
    "device_id": "robot_001",
    "name": "客厅小车",
    "platform_type": 1
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `device_id` | string | ✅ | 设备唯一标识 |
| `name` | string | ✅ | 设备显示名称 |
| `platform_type` | int | ✅ | 平台类型: `1`=小车, `2`=四足 |

**响应** `200`: 设备信息对象

**错误** `400`: device_id 已存在

---

### PUT `/api/devices/{device_id}` — 更新设备

更新设备名称或配置。

**请求体**:
```json
{
    "name": "新名称",
    "config_json": "{\"key\": \"value\"}"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | string | ❌ | 新名称 |
| `config_json` | string | ❌ | JSON 配置字符串 |

**响应** `200`: 更新后的设备信息

---

### DELETE `/api/devices/{device_id}` — 删除设备

🔒 **仅限 admin 角色**

删除设备及其关联数据。

**响应** `200`:
```json
{
    "message": "Device deleted"
}
```

---

### GET `/api/devices/{device_id}/status` — 设备状态

获取设备在线状态及最新遥测快照。

**响应** `200`:
```json
{
    "device_id": "robot_001",
    "is_online": true,
    "last_heartbeat": "2025-01-01T12:00:00Z",
    "latest_telemetry": {
        "battery_mv": 7400,
        "cpu_temp": 45.2,
        "imu_data": "..."
    }
}
```

---

## 3. 远程控制 API

前缀: `/api/control`

🔒 所有端点需要认证

### POST `/api/control/{device_id}/command` — 发送控制指令

通过 MQTT 向机器人发送控制指令。

**路径参数**: `device_id` — 目标设备

**请求体**:
```json
{
    "action": "move",
    "params": {
        "linear_speed": 0.5,
        "angular_speed": 0.0
    }
}
```

**支持的 action**:

| action | params | 说明 |
|--------|--------|------|
| `move` | `{linear_speed: float, angular_speed: float}` | 运动控制 |
| `stop` | — | 停止运动 |
| `set_led` | `{r: 0-255, g: 0-255, b: 0-255}` | LED 颜色 |
| `play_sound` | `{text: string}` | TTS 播放 |
| `start_mapping` | — | 开始 SLAM 建图 |
| `stop_mapping` | — | 停止建图 |
| `calibrate` | `{type: "imu"/"servo"/...}` | 传感器校准 |

**响应** `200`:
```json
{
    "success": true,
    "message": "Command sent",
    "command_id": "abc123def456"
}
```

**错误** `404`: 设备不存在或不在线

---

### POST `/api/control/{device_id}/stop` — 紧急停止

向设备发送紧急停止指令。

**响应** `200`:
```json
{
    "success": true,
    "message": "Emergency stop sent",
    "command_id": "..."
}
```

---

## 4. 地图 API

前缀: `/api/maps`

🔒 所有端点需要认证

### GET `/api/maps/` — 地图列表

获取所有地图，可按设备筛选。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `device_id` | string | ❌ | 按设备筛选 |

**响应** `200`:
```json
[
    {
        "id": "uuid-string",
        "device_id": "robot_001",
        "name": "客厅地图",
        "resolution": 0.05,
        "width": 200,
        "height": 200,
        "created_at": "2025-01-01T12:00:00Z"
    }
]
```

---

### GET `/api/maps/{map_id}` — 地图详情

获取地图详情，含 Base64 编码的栅格数据。

**响应** `200`:
```json
{
    "map_info": {
        "id": "uuid-string",
        "device_id": "robot_001",
        "name": "客厅地图",
        "resolution": 0.05,
        "width": 200,
        "height": 200,
        "created_at": "2025-01-01T12:00:00Z"
    },
    "grid_data": "base64-encoded-binary-data"
}
```

---

### GET `/api/maps/{map_id}/image` — 地图图片

获取地图的 PNG 图片（流式响应）。

**响应**: `image/png` 二进制流

---

### POST `/api/maps/{device_id}/start` — 开始建图

向设备发送建图开始指令。

**响应** `200`:
```json
{
    "success": true,
    "message": "Mapping started"
}
```

---

### POST `/api/maps/{device_id}/stop` — 停止建图

停止建图并保存地图。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `name` | string | ❌ | 地图名称，默认 `"default"` |

**响应** `200`:
```json
{
    "success": true,
    "message": "Mapping stopped and saved",
    "map_id": "uuid-string"
}
```

---

### DELETE `/api/maps/{map_id}` — 删除地图

删除指定地图。

**响应** `200`:
```json
{
    "message": "Map deleted"
}
```

---

## 5. 数据分析 API

前缀: `/api/analytics`

🔒 所有端点需要认证

### GET `/api/analytics/telemetry` — 遥测查询

查询设备遥测历史数据，支持时间范围筛选。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `device_id` | string | ✅ | 设备标识 |
| `start_time` | string | ❌ | 开始时间 (ISO 8601) |
| `end_time` | string | ❌ | 结束时间 (ISO 8601) |
| `limit` | int | ❌ | 返回条数，默认 100，最大 1000 |

**响应** `200`:
```json
[
    {
        "id": 1,
        "device_id": "robot_001",
        "timestamp": "2025-01-01T12:00:00Z",
        "battery_mv": 7400,
        "cpu_temp": 45.2,
        "imu_data": "{\"ax\": 0.01, \"ay\": -0.02, ...}",
        "extras": "{...}"
    }
]
```

---

### GET `/api/analytics/summary/{device_id}` — 设备统计摘要

获取设备遥测统计信息。

**响应** `200`:
```json
{
    "device_id": "robot_001",
    "avg_battery": 7200,
    "min_battery": 6800,
    "record_count": 1500,
    "online_duration_s": 86400
}
```

---

### DELETE `/api/analytics/cleanup` — 清理旧数据

🔒 **仅限 admin 角色**

删除指定天数前的遥测记录。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `days` | int | ❌ | 保留天数，默认 30 |

**响应** `200`:
```json
{
    "message": "Cleaned up records older than 30 days",
    "deleted_count": 500
}
```

---

## 6. 对话 API

前缀: `/api/conversation`

### POST `/api/conversation/chat` — 文字对话

向在线 LLM 发送文字消息，返回回复及可能的设备操作指令。

**请求体**:
```json
{
    "message": "让小车前进",
    "device_id": "robot_001",
    "conversation_id": "conv_abc123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `message` | string | ✅ | 用户消息 |
| `device_id` | string | ❌ | 关联设备 (用于执行指令) |
| `conversation_id` | string | ❌ | 对话 ID (用于上下文追踪) |

**响应** `200`:
```json
{
    "reply": "好的，我已经让小车向前移动了。",
    "conversation_id": "conv_abc123",
    "actions": [
        {
            "device_id": "robot_001",
            "action": "move",
            "params": {"linear_speed": 0.3, "angular_speed": 0},
            "status": "executed"
        }
    ]
}
```

---

### GET `/api/conversation/history` — 对话历史

获取指定对话的消息历史。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `conversation_id` | string | ✅ | 对话 ID |

**响应** `200`:
```json
{
    "conversation_id": "conv_abc123",
    "messages": [
        {"role": "user", "content": "让小车前进"},
        {"role": "assistant", "content": "好的，我已经让小车向前移动了。"}
    ]
}
```

---

### DELETE `/api/conversation/history` — 清除对话历史

清除指定对话的消息记录。

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `conversation_id` | string | ✅ | 对话 ID |

**响应** `200`:
```json
{
    "message": "History cleared"
}
```

---

## 7. WebSocket 端点

### WS `/ws/stream/{device_id}` — 机器人数据流

**方向**: 机器人 → 后端

接收机器人发送的 LiDAR 扫描数据，用于后端 SLAM 处理。

**连接**: 机器人端 `ws_streamer` 子模块自动连接

**消息格式**: msgpack 二进制编码
```python
{
    "scan": {
        "ranges": [float, ...],       # 距离数组
        "angle_min": float,            # 起始角度
        "angle_max": float             # 结束角度
    },
    "pose": {
        "x": float,                    # 位置 X (米)
        "y": float,                    # 位置 Y (米)
        "theta": float                 # 朝向角 (弧度)
    }
}
```

---

### WS `/ws/monitor/{device_id}` — 前端地图监控

**方向**: 后端 → 前端

向前端客户端实时推送处理后的地图数据。

**连接**: 前端页面自动连接

**消息格式**: 二进制帧
```
[4B magic "MAP\x00"]
[4B width LE]
[4B height LE]
[4B resolution IEEE754 float]
[zlib compressed grid data]
```

支持多客户端同时连接，由 `ConnectionManager` 管理广播。

---

### WS `/ws/conversation/{device_id}` — 实时对话

**方向**: 双向 (前端 ↔ 后端)

实时对话 WebSocket，支持流式 LLM 回复和设备指令执行。

**连接参数**:

| 参数 | 说明 |
|------|------|
| `token` | 可选，Bearer JWT 令牌 (query string) |

**客户端消息**:
```json
{
    "message": "让小车转个圈",
    "conversation_id": "conv_abc123"
}
```

**服务端回复**:
```json
{
    "reply": "好的，我正在让小车转圈。",
    "conversation_id": "conv_abc123",
    "actions": [
        {
            "device_id": "robot_001",
            "action": "move",
            "params": {"linear_speed": 0, "angular_speed": 1.0},
            "status": "executed"
        }
    ]
}
```

---

## 8. 系统端点

前缀: `/api/system`

🔒 所有端点需要认证（健康检查除外）

### GET `/api/health` — 健康检查

无需认证。

**响应** `200`:
```json
{
    "status": "ok",
    "service": "AC_FS32 Control Server",
    "version": "1.2.1"
}
```

---

### GET `/api/system/status` — 系统状态

🔒 **需要认证**

获取系统运行状态和 MQTT 连接信息。

**响应** `200`:
```json
{
    "status": "ok",
    "version": "1.2.1",
    "mqtt": {
        "host": "localhost",
        "port": 1883,
        "connected": true
    }
}
```

---

### GET `/api/system/config` — 系统配置

🔒 **需要认证**

获取系统配置信息，包括 MQTT、LLM 和用户列表。

**响应** `200`:
```json
{
    "mqtt": {
        "host": "localhost",
        "port": 1883,
        "connected": true
    },
    "llm": {
        "provider": "ollama",
        "model": "qwen2.5:7b",
        "api_url": "http://localhost:11434/v1"
    },
    "users": [
        {
            "username": "admin",
            "role": "admin",
            "created_at": "2025-01-01T00:00:00Z"
        }
    ]
}
```

---

### PUT `/api/system/config` — 更新系统配置

🔒 **需要认证**

更新系统配置（当前仅支持 LLM 配置，运行时生效）。

**请求体**:
```json
{
    "llm": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "api_url": "https://api.openai.com/v1"
    }
}
```

**响应** `200`:
```json
{
    "success": true,
    "message": "配置已更新"
}
```

---

## 9. 数据模型

### User

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID | 主键 |
| `username` | string | 用户名 (唯一) |
| `password_hash` | string | bcrypt 哈希密码 |
| `role` | string | 角色: `admin` / `operator` / `viewer` |
| `is_active` | bool | 账号是否启用 |
| `created_at` | datetime | 创建时间 (UTC) |

### Device

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID | 主键 |
| `device_id` | string | 设备标识 (唯一) |
| `name` | string | 显示名称 |
| `platform_type` | int | 平台: `1`=小车, `2`=四足 |
| `is_online` | bool | 在线状态 |
| `last_heartbeat` | datetime | 最后心跳时间 |
| `config_json` | string | JSON 配置 |
| `created_at` | datetime | 注册时间 (UTC) |

### TelemetryRecord

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | int | 自增主键 |
| `device_id` | UUID FK | 关联设备 |
| `timestamp` | datetime | 记录时间 (索引) |
| `battery_mv` | int | 电池电压 (mV) |
| `cpu_temp` | float | CPU 温度 (°C) |
| `imu_data` | string | 6 轴 IMU (JSON) |
| `extras` | string | 附加数据 (JSON) |

### Map

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | UUID | 主键 |
| `device_id` | UUID FK | 关联设备 |
| `name` | string | 地图名称 |
| `resolution` | float | 分辨率 (米/像素，默认 0.05) |
| `width` | int | 栅格宽度 |
| `height` | int | 栅格高度 |
| `grid_data` | bytes | 占据栅格二进制数据 |
| `created_at` | datetime | 创建时间 |
| `updated_at` | datetime | 更新时间 |

### ConversationMessage

| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | int | 自增主键 |
| `user_id` | UUID FK | 关联用户 |
| `device_id` | string | 关联设备 (可选) |
| `role` | string | 角色: `user` / `assistant` / `system` |
| `content` | string | 消息内容 |
| `created_at` | datetime | 创建时间 |

---

## 10. 认证机制

### JWT 令牌

- **算法**: HS256 (HMAC SHA-256)
- **有效期**: 24 小时 (1440 分钟)
- **传递方式**: `Authorization: Bearer {token}` 请求头

### 令牌载荷

```json
{
    "sub": "user-uuid",
    "username": "admin",
    "role": "admin",
    "exp": 1704153600,
    "iat": 1704067200
}
```

### 角色权限

| 操作 | admin | operator | viewer |
|------|-------|----------|--------|
| 查看设备/地图/遥测 | ✅ | ✅ | ✅ |
| 发送控制指令 | ✅ | ✅ | ❌ |
| 注册/更新设备 | ✅ | ✅ | ❌ |
| 删除设备 | ✅ | ❌ | ❌ |
| 清理遥测数据 | ✅ | ❌ | ❌ |

### 密码加密

- **算法**: bcrypt
- **库**: passlib (CryptContext)

---

## 11. 错误码

| HTTP 状态码 | 说明 |
|-------------|------|
| `200` | 成功 |
| `400` | 请求参数错误 / 数据重复 |
| `401` | 未认证 / 令牌过期 / 令牌无效 |
| `403` | 权限不足 |
| `404` | 资源不存在 |
| `500` | 服务器内部错误 |

### CORS 配置

允许的源:
- `http://localhost:3000`
- `http://localhost:5173`
- `http://127.0.0.1:3000`
- `http://127.0.0.1:5173`

---

## 附录：MQTT 控制指令格式

后端通过 MQTT 向机器人发送的指令格式：

```json
{
    "action": "move",
    "params": {
        "linear_speed": 0.5,
        "angular_speed": 0.0
    },
    "command_id": "abc123def456"
}
```

**Topic**: `ac_fs32/{device_id}/control`  
**QoS**: 1
