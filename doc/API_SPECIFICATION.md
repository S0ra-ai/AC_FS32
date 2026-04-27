# AC_FS32 前端 API 规范文档

## 概述

本文档定义 AC_FS32 后端为前端提供的所有新增 API 端点。按照 OpenAPI 3.0 标准规范，分优先级实现（P0 必须、P1 重要、P2 可选）。

**基础信息**：
- 基础 URL：`http://localhost:8000/api`
- 认证方式：Bearer Token (JWT)
- 响应格式：JSON
- 统一响应体格式：`ApiResponse`
- 分页：Offset-based (page, limit)
- 缓存策略：Redis (key-value, TTL 配置)

---

## 统一响应格式

```json
{
  "success": true,
  "code": 200,
  "message": "Operation successful",
  "data": {},
  "timestamp": "2024-03-19T10:30:00Z"
}
```

**字段说明**：
- `success` (bool): 请求是否成功
- `code` (int): HTTP 状态码（200/201/400/401/403/404/409/500）
- `message` (str): 人类可读的消息
- `data` (object): 响应数据（失败时为 null）
- `timestamp` (str): 服务器时间戳（ISO 8601）

---

## 分页规则

**查询参数**：
```
GET /api/resource?page=1&limit=20
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 100,
      "pages": 5
    }
  }
}
```

---

## 缓存策略

| 资源 | 端点 | TTL | 策略 |
|------|------|-----|------|
| 用户统计 | GET /api/user/stats | 5 分钟 | Cache-Control: max-age=300 |
| 在线设备数 | GET /api/devices/online-count | 30 秒 | Cache-Control: max-age=30 |
| 设备列表 | GET /api/devices | 1 分钟 | Cache-Control: max-age=60 |
| 遥测历史 | GET /api/devices/{id}/telemetry/history | 10 分钟 | Cache-Control: max-age=600 |
| 地图进度 | GET /api/maps/current-progress | 30 秒 | Cache-Control: max-age=30 |
| 地图缩略图 | GET /api/maps/{id}/preview | 1 小时 | Cache-Control: max-age=3600 |
| 对话列表 | GET /api/conversations | 2 分钟 | Cache-Control: max-age=120 |
| 任务列表 | GET /api/tasks | 1 分钟 | Cache-Control: max-age=60 |
| 通知列表 | GET /api/notifications | 30 秒 | Cache-Control: max-age=30 |

**缓存键命名规范** (Redis):
```
user:{user_id}:stats
devices:online-count
device:{device_id}:telemetry:history:{metric}
map:{map_id}:preview:{width}:{height}
conversations:{user_id}:list:{page}
tasks:{user_id}:{status}:{page}
notifications:{user_id}:unread
```

---

## 权限模型 (RBAC)

| 角色 | 权限 | 端点示例 |
|------|------|---------|
| admin | 完全访问 | 所有端点 |
| operator | 设备管理、控制、数据查询 | /api/devices/*, /api/maps/*, /api/tasks/* |
| viewer | 仅读权限 | GET 类端点、/api/conversations/* |

**权限检查方式**：
- 在路由函数中使用 `Depends(get_current_user)` 获取当前用户
- 检查用户 role 字段：`if current_user.role not in ["admin", "operator"]`

---

## P0 优先级端点

### 1. 用户统计 (WEB-01)

**端点**：`GET /api/user/stats`

**描述**：获取当前用户的运动统计数据

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "this_week_exercise_time": 3600,
    "this_week_exercise_count": 12,
    "total_medals": 5,
    "completion_rate": 0.85,
    "this_week_sessions": [
      {
        "date": "2024-03-19",
        "duration_seconds": 300,
        "distance_meters": 150,
        "calories": 45
      }
    ]
  }
}
```

**字段说明**：
- `this_week_exercise_time` (int): 本周总运动时间（秒）
- `this_week_exercise_count` (int): 本周运动次数
- `total_medals` (int): 获得勋章数
- `completion_rate` (float): 计划完成率 (0-1)
- `this_week_sessions` (array): 本周运动详情

**错误码**：
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=300`

**权限要求**：`viewer`, `operator`, `admin`

---

### 2. 在线设备数 (WEB-02)

**端点**：`GET /api/devices/online-count`

**描述**：获取当前在线设备总数

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "online": 5,
    "offline": 3,
    "total": 8
  }
}
```

**字段说明**：
- `online` (int): 在线设备数
- `offline` (int): 离线设备数
- `total` (int): 总设备数

**错误码**：
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=30`

**权限要求**：`viewer`, `operator`, `admin`

---

### 3. 设备快速状态 (WEB-02)

**端点**：`GET /api/devices/{device_id}/status`

**描述**：获取指定设备的快速状态信息

**路径参数**：
- `device_id` (str): 设备 ID

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "device_id": "robot-001",
    "name": "客厅机器人",
    "is_online": true,
    "battery_percentage": 85,
    "cpu_temperature": 45.5,
    "last_heartbeat": "2024-03-19T10:28:00Z",
    "status": "idle"
  }
}
```

**字段说明**：
- `device_id` (str): 设备唯一标识
- `name` (str): 设备名称
- `is_online` (bool): 是否在线
- `battery_percentage` (int): 电池百分比 (0-100)
- `cpu_temperature` (float): CPU 温度（℃）
- `last_heartbeat` (str): 最后心跳时间（ISO 8601）
- `status` (str): 设备状态（idle/moving/mapping/charging）

**错误码**：
- 401: 未授权
- 404: 设备不存在
- 500: 服务器错误

**缓存策略**：不缓存（实时数据）

**权限要求**：用户必须拥有或被授权该设备

---

### 4. 设备列表（分组过滤） (WEB-02, WEB-03)

**端点**：`GET /api/devices`

**描述**：获取设备列表，支持分组过滤

**请求参数**：
```
page: int (default=1)
limit: int (default=20)
group: enum(online, offline, room_type) (optional)
room: str (optional) - 当 group=room_type 时指定房间
search: str (optional) - 按设备名称搜索
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "robot-001",
        "device_id": "robot-001",
        "name": "客厅机器人",
        "is_online": true,
        "last_heartbeat": "2024-03-19T10:28:00Z",
        "battery_percentage": 85,
        "platform_type": 1,
        "created_at": "2024-01-15T08:00:00Z"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 42,
      "pages": 3
    }
  }
}
```

**错误码**：
- 400: 参数错误
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=60`

**权限要求**：`viewer`, `operator`, `admin`

---

### 5. 遥测历史数据 (WEB-03)

**端点**：`GET /api/devices/{device_id}/telemetry/history`

**描述**：获取设备指定时间范围的遥测历史数据

**路径参数**：
- `device_id` (str): 设备 ID

**请求参数**：
```
hours: int (default=6) - 过去 N 小时的数据
metric: str (comma-separated) - 指标名称: battery, cpu_temp, memory, network_signal
start_time: str (optional) - ISO 8601 格式，覆盖 hours 参数
end_time: str (optional) - ISO 8601 格式
interval: str (default=auto) - 数据粒度: 1m, 5m, 15m, 1h
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "device_id": "robot-001",
    "metrics": [
      {
        "name": "battery",
        "unit": "%",
        "datapoints": [
          {
            "timestamp": "2024-03-19T10:00:00Z",
            "value": 90
          },
          {
            "timestamp": "2024-03-19T10:05:00Z",
            "value": 89
          }
        ]
      },
      {
        "name": "cpu_temp",
        "unit": "°C",
        "datapoints": [
          {
            "timestamp": "2024-03-19T10:00:00Z",
            "value": 42.5
          }
        ]
      }
    ]
  }
}
```

**错误码**：
- 400: 参数错误（无效时间范围、不支持的指标等）
- 401: 未授权
- 404: 设备不存在
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=600`

**权限要求**：用户必须拥有或被授权该设备

---

### 6. 遥测数据导出 (WEB-03)

**端点**：`POST /api/devices/{device_id}/telemetry/export`

**描述**：导出设备遥测数据为 CSV 或 JSON 格式

**路径参数**：
- `device_id` (str): 设备 ID

**请求参数**：
```
format: enum(csv, json) (default=csv)
since: str - ISO 8601 格式，起始日期
until: str (optional) - ISO 8601 格式，结束日期（默认现在）
metric: str (comma-separated) - 指标名称
```

**响应体**（流式）：
- CSV 格式：`timestamp,battery,cpu_temp,...`
- JSON 格式：与历史数据端点相同结构

**错误码**：
- 400: 参数错误
- 401: 未授权
- 404: 设备不存在 / 无数据
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`operator`, `admin`

---

### 7. 地图当前建图进度 (WEB-04)

**端点**：`GET /api/maps/current-progress`

**描述**：获取当前建图任务的实时进度

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "is_mapping": true,
    "progress_percentage": 65,
    "coverage_percentage": 65,
    "area_square_meters": 45.8,
    "frame_count": 1230,
    "estimated_completion_seconds": 300,
    "started_at": "2024-03-19T10:00:00Z",
    "mapping_session_id": "session-abc123"
  }
}
```

**字段说明**：
- `is_mapping` (bool): 是否正在建图
- `progress_percentage` (float): 进度百分比 (0-100)
- `coverage_percentage` (float): 覆盖率 (0-100)
- `area_square_meters` (float): 已建图面积（平方米）
- `frame_count` (int): 已处理帧数
- `estimated_completion_seconds` (int): 预估完成剩余秒数
- `started_at` (str): 建图开始时间（ISO 8601）
- `mapping_session_id` (str): 建图会话 ID

**错误码**：
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=30`

**权限要求**：`viewer`, `operator`, `admin`

---

### 8. 地图元数据 (WEB-04)

**端点**：`GET /api/maps/{map_id}/metadata`

**描述**：获取地图的网格质量和元数据

**路径参数**：
- `map_id` (str): 地图 ID

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "id": "map-001",
    "name": "客厅地图",
    "created_at": "2024-03-19T08:00:00Z",
    "resolution": 0.05,
    "width_cells": 200,
    "height_cells": 150,
    "quality": "high",
    "total_area_m2": 45.8,
    "processed_frames": 1230,
    "loop_closures": 8,
    "estimated_error_mm": 50,
    "grid_quality_map": {
      "high": 0.80,
      "medium": 0.15,
      "low": 0.05
    }
  }
}
```

**字段说明**：
- `quality` (enum): 整体质量评级（high/medium/low）
- `grid_quality_map` (object): 栅格质量分布百分比
- `estimated_error_mm` (int): 估计累积误差（毫米）

**错误码**：
- 401: 未授权
- 404: 地图不存在
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=600`

**权限要求**：用户必须拥有或被授权该地图

---

### 9. 地图缩略图预览 (WEB-04)

**端点**：`GET /api/maps/{map_id}/preview`

**描述**：获取地图缩略图，支持动态缩放和叠加层

**路径参数**：
- `map_id` (str): 地图 ID

**请求参数**：
```
width: int (default=400) - 输出宽度
height: int (default=300) - 输出高度
overlay: str (comma-separated, optional)
  - robot_position: 显示机器人位置
  - trajectory: 显示运动轨迹
  - frontier: 显示探索前沿
  - nogo_zones: 显示禁区
```

**响应体**：
- Content-Type: `image/png`
- 二进制图像数据

**示例 curl**：
```bash
curl -H "Authorization: Bearer <token>" \
  "http://localhost:8000/api/maps/map-001/preview?width=600&height=450&overlay=robot_position,trajectory" \
  -o map.png
```

**错误码**：
- 400: 参数错误（尺寸过大等）
- 401: 未授权
- 404: 地图不存在
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=3600`

**权限要求**：用户必须拥有或被授权该地图

---

### 10. 保存无人区标记 (WEB-04)

**端点**：`PUT /api/maps/{map_id}/nogo-zones`

**描述**：在地图上标记并保存无人区（禁行区）

**路径参数**：
- `map_id` (str): 地图 ID

**请求体**：
```json
{
  "zones": [
    {
      "id": "zone-1",
      "name": "楼梯区域",
      "shape": "polygon",
      "points": [
        {"x": 10, "y": 20},
        {"x": 50, "y": 20},
        {"x": 50, "y": 40},
        {"x": 10, "y": 40}
      ],
      "priority": "high"
    },
    {
      "id": "zone-2",
      "name": "电器区",
      "shape": "circle",
      "center": {"x": 100, "y": 100},
      "radius": 30,
      "priority": "medium"
    }
  ]
}
```

**响应体**：
```json
{
  "success": true,
  "message": "无人区已保存",
  "data": {
    "map_id": "map-001",
    "zones_count": 2,
    "updated_at": "2024-03-19T10:35:00Z"
  }
}
```

**错误码**：
- 400: 参数错误（无效坐标等）
- 401: 未授权
- 403: 无权限编辑该地图
- 404: 地图不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`operator`, `admin`

---

### 11. 任务列表（过滤） (WEB-08)

**端点**：`GET /api/tasks`

**描述**：获取任务列表，支持状态过滤

**请求参数**：
```
status: enum(pending, running, completed, failed) (optional)
page: int (default=1)
limit: int (default=20)
sort_by: enum(created_at, updated_at, name) (default=updated_at)
sort_order: enum(asc, desc) (default=desc)
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "task-001",
        "name": "清扫客厅",
        "status": "running",
        "progress_percentage": 45,
        "created_at": "2024-03-19T09:00:00Z",
        "updated_at": "2024-03-19T10:30:00Z",
        "estimated_completion": "2024-03-19T10:45:00Z",
        "device_id": "robot-001"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 156,
      "pages": 8
    }
  }
}
```

**错误码**：
- 400: 参数错误
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=60`

**权限要求**：`viewer`, `operator`, `admin`

---

### 12. 任务 DAG 结构 (WEB-08)

**端点**：`GET /api/tasks/{task_id}/dag`

**描述**：获取任务的有向无环图（DAG）执行结构

**路径参数**：
- `task_id` (str): 任务 ID

**请求参数**：无

**响应体**：
```json
{
  "success": true,
  "data": {
    "task_id": "task-001",
    "name": "清扫客厅",
    "status": "running",
    "dag": {
      "nodes": [
        {
          "id": "step-1",
          "type": "step",
          "label": "启动规划",
          "status": "completed",
          "started_at": "2024-03-19T09:00:00Z",
          "completed_at": "2024-03-19T09:05:00Z",
          "children": ["step-2"]
        },
        {
          "id": "step-2",
          "type": "step",
          "label": "路径规划",
          "status": "completed",
          "started_at": "2024-03-19T09:05:00Z",
          "completed_at": "2024-03-19T09:15:00Z",
          "children": ["step-3", "step-4"]
        },
        {
          "id": "step-3",
          "type": "action",
          "label": "移动到起点",
          "status": "running",
          "started_at": "2024-03-19T09:15:00Z",
          "children": []
        },
        {
          "id": "step-4",
          "type": "action",
          "label": "启动清扫",
          "status": "pending",
          "children": []
        }
      ],
      "execution_order": ["step-1", "step-2", "step-3", "step-4"]
    }
  }
}
```

**字段说明**：
- `nodes` (array): 任务节点列表
  - `id` (str): 节点唯一标识
  - `type` (enum): 节点类型（step/action/result）
  - `label` (str): 节点描述
  - `status` (enum): 执行状态（pending/running/completed/failed）
  - `children` (array): 依赖的后续节点 ID
- `execution_order` (array): 节点执行顺序

**错误码**：
- 401: 未授权
- 404: 任务不存在
- 500: 服务器错误

**缓存策略**：不缓存（DAG 可能实时变化）

**权限要求**：`viewer`, `operator`, `admin`

---

### 13. 事件追踪日志 (WEB-08)

**端点**：`GET /api/task-trace`

**描述**：获取任务执行的事件追踪日志（用于 Monitor DAG）

**请求参数**：
```
task_id: str (optional)
level: enum(debug, info, warning, error) (default=info)
since: str (optional) - ISO 8601 格式
until: str (optional) - ISO 8601 格式
limit: int (default=100)
page: int (default=1)
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "timestamp": "2024-03-19T09:00:00Z",
        "level": "info",
        "event_type": "task.started",
        "task_id": "task-001",
        "node_id": "step-1",
        "message": "任务开始执行",
        "metadata": {
          "device_id": "robot-001",
          "user_id": "user-123"
        }
      },
      {
        "timestamp": "2024-03-19T09:05:00Z",
        "level": "info",
        "event_type": "step.completed",
        "task_id": "task-001",
        "node_id": "step-1",
        "message": "步骤 '启动规划' 完成",
        "metadata": {
          "duration_seconds": 300,
          "result": "success"
        }
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 100,
      "total": 456,
      "pages": 5
    }
  }
}
```

**错误码**：
- 400: 参数错误
- 401: 未授权
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`viewer`, `operator`, `admin`

---

### 14. 通知列表 (WEB-08)

**端点**：`GET /api/notifications`

**描述**：获取用户通知，支持分类过滤

**请求参数**：
```
category: enum(system, device, task) (optional)
unread_only: bool (default=false)
page: int (default=1)
limit: int (default=20)
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "notif-001",
        "category": "device",
        "title": "设备离线",
        "message": "机器人 'robot-001' 已离线",
        "is_read": false,
        "created_at": "2024-03-19T10:30:00Z",
        "device_id": "robot-001"
      },
      {
        "id": "notif-002",
        "category": "task",
        "title": "任务完成",
        "message": "清扫任务 'task-001' 已完成",
        "is_read": false,
        "created_at": "2024-03-19T10:25:00Z",
        "task_id": "task-001"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 45,
      "pages": 3
    }
  }
}
```

**错误码**：
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=30`

**权限要求**：用户只能查看自己的通知

---

### 15. 标记通知已读 (WEB-08)

**端点**：`PUT /api/notifications/{notification_id}/read`

**描述**：将指定通知标记为已读

**路径参数**：
- `notification_id` (str): 通知 ID

**请求体**：无

**响应体**：
```json
{
  "success": true,
  "message": "通知已标记为已读",
  "data": {
    "id": "notif-001",
    "is_read": true
  }
}
```

**错误码**：
- 401: 未授权
- 404: 通知不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：用户只能标记自己的通知

---

### 16. 删除通知 (WEB-08)

**端点**：`DELETE /api/notifications/{notification_id}`

**描述**：删除指定通知

**路径参数**：
- `notification_id` (str): 通知 ID

**请求体**：无

**响应体**：
```json
{
  "success": true,
  "message": "通知已删除"
}
```

**错误码**：
- 401: 未授权
- 404: 通知不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：用户只能删除自己的通知

---

## P1 优先级端点

### 17. 对话列表（分类） (WEB-05)

**端点**：`GET /api/conversations`

**描述**：获取对话列表，支持按日期分组

**请求参数**：
```
page: int (default=1)
limit: int (default=20)
group_by: enum(date, week, month) (optional)
search: str (optional) - 按内容搜索
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "conv-001",
        "device_id": "robot-001",
        "topic": "今天的运动计划",
        "message_count": 12,
        "created_at": "2024-03-19T09:00:00Z",
        "updated_at": "2024-03-19T10:30:00Z",
        "last_message": "好的，我已经为你规划好了路线"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 89,
      "pages": 5
    }
  }
}
```

**错误码**：
- 400: 参数错误
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=120`

**权限要求**：`viewer`, `operator`, `admin`

---

### 18. 对话完整历史 (WEB-05)

**端点**：`GET /api/conversations/{conversation_id}/history`

**描述**：获取指定对话的完整消息历史

**路径参数**：
- `conversation_id` (str): 对话 ID

**请求参数**：
```
page: int (default=1)
limit: int (default=50)
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "id": "conv-001",
    "device_id": "robot-001",
    "topic": "今天的运动计划",
    "messages": [
      {
        "id": "msg-001",
        "role": "user",
        "content": "帮我规划今天的运动",
        "created_at": "2024-03-19T09:00:00Z"
      },
      {
        "id": "msg-002",
        "role": "assistant",
        "content": "好的，根据你的偏好，我建议...",
        "created_at": "2024-03-19T09:00:30Z"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 50,
      "total": 12,
      "pages": 1
    }
  }
}
```

**错误码**：
- 401: 未授权
- 404: 对话不存在
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=600`

**权限要求**：用户必须拥有或被授权该对话

---

### 19. 对话记录导出 (WEB-05)

**端点**：`POST /api/conversations/export`

**描述**：导出对话记录为 PDF 或 TXT 格式

**请求体**：
```json
{
  "conversation_ids": ["conv-001", "conv-002"],
  "format": "pdf"
}
```

**响应体**（流式）：
- Content-Type: `application/pdf` 或 `text/plain`
- 二进制文档数据

**错误码**：
- 400: 参数错误
- 401: 未授权
- 404: 对话不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`operator`, `admin`

---

### 20. 修改密码 (WEB-07)

**端点**：`POST /api/user/password-change`

**描述**：修改当前用户密码

**请求体**：
```json
{
  "old_password": "current_password",
  "new_password": "new_secure_password",
  "confirm_password": "new_secure_password"
}
```

**响应体**：
```json
{
  "success": true,
  "message": "密码已修改成功"
}
```

**错误码**：
- 400: 密码不匹配 / 新旧密码相同
- 401: 旧密码错误 / 未授权
- 422: 密码过弱
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：用户只能修改自己的密码

---

### 21. 启用两步认证 (WEB-07)

**端点**：`POST /api/user/2fa/enable`

**描述**：启用两步认证（TOTP）

**请求体**：
```json
{
  "password": "user_password"
}
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "qr_code": "data:image/png;base64,...",
    "secret": "JBSWY3DPEBLW64TMMQ",
    "backup_codes": [
      "1234-5678",
      "2345-6789",
      ...
    ]
  }
}
```

**字段说明**：
- `qr_code` (str): Base64 编码的二维码图像
- `secret` (str): TOTP 密钥
- `backup_codes` (array): 备用码（用于恢复）

**错误码**：
- 401: 密码错误 / 未授权
- 409: 已启用 2FA
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：用户只能为自己启用 2FA

---

### 22. 共享设备 (WEB-09)

**端点**：`POST /api/devices/{device_id}/share`

**描述**：与其他用户共享设备访问权限

**路径参数**：
- `device_id` (str): 设备 ID

**请求体**：
```json
{
  "target_user_id": "user-456",
  "permission": "viewer",
  "valid_until": "2024-12-31T23:59:59Z"
}
```

**响应体**：
```json
{
  "success": true,
  "message": "设备已共享",
  "data": {
    "device_id": "robot-001",
    "shared_with": "user-456",
    "permission": "viewer",
    "created_at": "2024-03-19T10:40:00Z",
    "valid_until": "2024-12-31T23:59:59Z"
  }
}
```

**字段说明**：
- `permission` (enum): 权限级别（viewer/operator/admin）

**错误码**：
- 400: 参数错误（用户不存在等）
- 401: 未授权
- 403: 无权限共享该设备
- 404: 设备不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`operator`, `admin` 或设备所有者

---

### 23. 已授权设备列表 (WEB-09)

**端点**：`GET /api/devices/authorized`

**描述**：获取他人共享给当前用户的设备列表

**请求参数**：
```
page: int (default=1)
limit: int (default=20)
```

**响应体**：
```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": "robot-002",
        "name": "邻居的机器人",
        "owner_id": "user-456",
        "permission": "viewer",
        "shared_at": "2024-03-15T08:00:00Z",
        "valid_until": "2024-12-31T23:59:59Z"
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 20,
      "total": 3,
      "pages": 1
    }
  }
}
```

**错误码**：
- 401: 未授权
- 500: 服务器错误

**缓存策略**：`Cache-Control: max-age=60`

**权限要求**：`viewer`, `operator`, `admin`

---

### 24. 撤销共享 (WEB-09)

**端点**：`DELETE /api/devices/{device_id}/revoke-access`

**描述**：撤销对指定用户的设备共享

**路径参数**：
- `device_id` (str): 设备 ID

**请求参数**：
```
target_user_id: str (required) - 要撤销共享的用户 ID
```

**响应体**：
```json
{
  "success": true,
  "message": "共享已撤销"
}
```

**错误码**：
- 400: 参数错误
- 401: 未授权
- 403: 无权限撤销该共享
- 404: 设备不存在 / 共享不存在
- 500: 服务器错误

**缓存策略**：不缓存

**权限要求**：`operator`, `admin` 或设备所有者

---

## P2 可选端点

### 25. 任务重新执行

**端点**：`POST /api/tasks/{task_id}/retry`

**描述**：重新执行失败的任务

**路径参数**：
- `task_id` (str): 任务 ID

**请求体**：
```json
{
  "reset_parameters": false
}
```

**响应体**：
```json
{
  "success": true,
  "message": "任务已重新开始执行",
  "data": {
    "new_task_id": "task-002",
    "status": "pending"
  }
}
```

---

### 26. 批量操作

**端点**：`POST /api/devices/batch`

**描述**：对多个设备执行批量操作

**请求体**：
```json
{
  "device_ids": ["robot-001", "robot-002"],
  "action": "reboot",
  "parameters": {}
}
```

---

### 27. 通知推送 Webhooks

**端点**：`POST /api/webhooks/register`

**描述**：注册事件推送 Webhook

**请求体**：
```json
{
  "url": "https://example.com/webhook",
  "events": ["task.completed", "device.offline"],
  "secret": "webhook_secret_key"
}
```

---

### 28. 数据同步（增量）

**端点**：`GET /api/sync/delta`

**描述**：获取上次同步后的增量数据

**请求参数**：
```
last_sync_timestamp: str - ISO 8601 格式
resource_types: str (comma-separated) - device, map, task, conversation
```

---

## OpenAPI 3.0 完整规范

完整的 OpenAPI 规范见 `backend/openapi.yaml`（待生成）

基础结构：
```yaml
openapi: "3.0.0"
info:
  title: "AC_FS32 Frontend API"
  version: "1.0.0"
  description: "Frontend REST API Specification"
servers:
  - url: "http://localhost:8000/api"
paths:
  /user/stats:
    get:
      # 见上文详细规范
  /devices/online-count:
    get:
      # 见上文详细规范
  # ... 其他端点
components:
  schemas:
    ApiResponse:
      type: object
      properties:
        success:
          type: boolean
        code:
          type: integer
        message:
          type: string
        data:
          type: object
        timestamp:
          type: string
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
```

---

## 数据库 Schema 变更

### 新增表

#### 1. TelemetryRecord（遥测记录）
```sql
CREATE TABLE telemetry_records (
    id VARCHAR(32) PRIMARY KEY,
    device_id VARCHAR(32) NOT NULL,
    metric_name VARCHAR(64) NOT NULL,
    metric_value FLOAT NOT NULL,
    unit VARCHAR(16),
    recorded_at DATETIME NOT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(id),
    INDEX idx_device_metric_time (device_id, metric_name, recorded_at)
);
```

#### 2. Notification（通知）
```sql
CREATE TABLE notifications (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(32) NOT NULL,
    category VARCHAR(32) NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT,
    is_read BOOLEAN DEFAULT FALSE,
    related_resource_id VARCHAR(32),
    related_resource_type VARCHAR(32),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    INDEX idx_user_unread (user_id, is_read),
    INDEX idx_created_at (created_at)
);
```

#### 3. DeviceShare（设备共享记录）
```sql
CREATE TABLE device_shares (
    id VARCHAR(32) PRIMARY KEY,
    device_id VARCHAR(32) NOT NULL,
    owner_id VARCHAR(32) NOT NULL,
    target_user_id VARCHAR(32) NOT NULL,
    permission VARCHAR(32) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    valid_until DATETIME,
    FOREIGN KEY (device_id) REFERENCES devices(id),
    FOREIGN KEY (owner_id) REFERENCES users(id),
    FOREIGN KEY (target_user_id) REFERENCES users(id),
    UNIQUE KEY unique_share (device_id, target_user_id)
);
```

#### 4. NoGoZone（无人区）
```sql
CREATE TABLE nogo_zones (
    id VARCHAR(32) PRIMARY KEY,
    map_id VARCHAR(32) NOT NULL,
    name VARCHAR(255),
    shape VARCHAR(32) NOT NULL,
    coordinates JSON NOT NULL,
    priority VARCHAR(32),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (map_id) REFERENCES maps(id),
    INDEX idx_map_id (map_id)
);
```

#### 5. TaskTrace（任务追踪）
```sql
CREATE TABLE task_traces (
    id VARCHAR(32) PRIMARY KEY,
    task_id VARCHAR(32) NOT NULL,
    node_id VARCHAR(32),
    event_type VARCHAR(64) NOT NULL,
    level VARCHAR(16) NOT NULL,
    message TEXT,
    metadata JSON,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(id),
    INDEX idx_task_time (task_id, created_at),
    INDEX idx_level (level)
);
```

### 现有表修改

#### Device 表扩展
```sql
ALTER TABLE devices ADD COLUMN battery_percentage INT DEFAULT 100;
ALTER TABLE devices ADD COLUMN cpu_temperature FLOAT DEFAULT 0.0;
ALTER TABLE devices ADD COLUMN last_heartbeat_time DATETIME;
ALTER TABLE devices ADD COLUMN platform_type INT DEFAULT 1;
```

#### Map 表扩展
```sql
ALTER TABLE maps ADD COLUMN resolution FLOAT DEFAULT 0.05;
ALTER TABLE maps ADD COLUMN grid_quality_map JSON;
ALTER TABLE maps ADD COLUMN estimated_error_mm INT;
```

---

## 缓存键设计

| 资源 | Redis Key | TTL | 说明 |
|------|-----------|-----|------|
| 用户统计 | `user:{user_id}:stats` | 5m | 本周运动统计 |
| 在线设备数 | `devices:online-count` | 30s | 全局统计 |
| 设备状态 | `device:{device_id}:status` | 10s | 实时状态 |
| 设备列表（分页） | `devices:list:{group}:{page}` | 1m | 分组列表 |
| 遥测历史 | `device:{device_id}:telemetry:{metric}:{hours}` | 10m | 历史数据 |
| 地图进度 | `maps:progress:{map_id}` | 30s | 建图进度 |
| 地图缩略图 | `map:{map_id}:preview:{w}:{h}:{overlay}` | 1h | 缓存图像 |
| 对话列表 | `conversations:{user_id}:list:{page}` | 2m | 对话列表 |
| 任务列表 | `tasks:{user_id}:{status}:{page}` | 1m | 任务列表 |
| 通知列表 | `notifications:{user_id}:list:{page}` | 30s | 通知列表 |
| 无人区 | `map:{map_id}:nogo-zones` | 10m | 禁区标记 |

**缓存清除策略**：
- 设备状态变化时清除 `device:{device_id}:*`
- 创建新任务时清除 `tasks:{user_id}:*`
- 新通知到达时清除 `notifications:{user_id}:*`
- 地图更新时清除 `maps:progress:*` 和 `map:*:preview:*`

---

## 总结

- **P0 优先级**：16 个核心端点（统计、设备、地图、任务、通知）
- **P1 优先级**：8 个重要端点（对话、用户设置、共享）
- **P2 可选**：4 个增强功能（重试、批量、Webhook、增量同步）
- **总计**：28 个 REST 端点

**推荐实现顺序**：
1. 基础框架 + 认证集成（已有）
2. P0 端点（2-3 周）
3. 数据库 Schema 扩展（并行）
4. 缓存层集成（1 周）
5. P1 端点（1-2 周）
6. P2 增强功能（可选，后续迭代）

