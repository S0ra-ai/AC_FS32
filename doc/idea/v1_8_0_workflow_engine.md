# v1.8.0 -- 工作流引擎与监控系统增强

> **状态**: 已完成
> **分支**: `feature/workflow-engine`

---

## 背景与动机

### 问题 1: 复杂行为需要多模块协同, 缺乏编排机制

机器人的高级行为 (如"跟随我") 需要多个子模块协同工作:

```
"跟随我" = 摄像头启动 + YOLO 检测 + PersonFollower 跟随 + TTS 语音反馈
"避障模式" = LiDAR 数据流开启 + 模式切换 + 导航模块联动
"紧急停止" = 底盘制动 + 跟随停止 + 语音提示 (并行)
```

当前实现中, 这些协同逻辑散落在各子模块内部, 存在以下问题:
- **强耦合**: 模块 A 直接调用模块 B 的方法, 违反松耦合原则
- **不可配置**: 行为流程硬编码, 修改需要改代码
- **不可观测**: 无法从外部看到多模块协同的执行进度
- **无法复用**: 相似的流程 (如"启动前检查设备") 在多处重复实现

### 问题 2: 监控前端缺乏深度诊断能力

v1.7.0 的 Monitor 提供了基础的事件流和模块管理, 但缺少:
- **事件拓扑图**: 无法直观看到"哪个模块发布/订阅了哪些事件"
- **工作流面板**: 无法浏览、可视化、执行工作流
- **事件详情**: 事件列表只有摘要, 无法查看完整数据
- **发布优化**: 事件类型过多, 缺少分类和搜索, 字段无说明

### 问题 3: 后端 API 信息不足

- `/api/event_types` 只返回类型名和字段, 缺少分类、描述、取值范围
- 无事件拓扑数据接口, 前端无法构建模块-事件关系图
- 无工作流管理接口

### 结论

需要一个**声明式、可配置、可观测**的工作流引擎作为核心组件, 配合监控系统升级,
实现"定义 JSON 即编排行为"的能力。

---

## 需求概述

### 1. WorkflowEngine -- 核心任务编排引擎

| 项目 | 说明 |
|------|------|
| 定位 | 核心组件, 位于 `src/core/WorkflowEngine.py` |
| 模式 | 单工作流模式 (同一时刻只运行一个, 避免资源冲突) |
| 定义 | JSON 声明式, 存放于 `config/workflows.json` |
| 驱动 | 事件驱动 -- 通过 EventBus 发布/订阅, 通过 StateStore 共享状态 |
| 可视化 | 步骤间 DAG 依赖关系, 前端可渲染有向无环图 |

### 2. Monitor v5.0 -- 监控系统增强

| 功能 | 说明 |
|------|------|
| 事件拓扑图 | SVG 可视化模块-事件订阅/发布关系 |
| 工作流面板 | 浏览工作流列表、DAG 图、执行/中止操作 |
| 事件发布增强 | 分类分组、搜索过滤、字段描述与取值范围提示 |
| 事件详情检查器 | 弹窗展示事件完整数据 (所有字段、来源、时间戳) |

### 3. 后端 API 增强

| 端点 | 说明 |
|------|------|
| `GET /api/event_types` | 增强: 返回分类、描述、字段元数据 |
| `GET /api/event_flow` | 新增: 模块-事件订阅拓扑数据 |
| `GET /api/workflows` | 新增: 工作流列表 |
| `GET /api/workflows/{id}` | 新增: 工作流详情 (含步骤) |
| `GET /api/workflows/running` | 新增: 当前运行状态 |
| `POST /api/workflows/{id}/execute` | 新增: 执行工作流 |
| `POST /api/workflows/abort` | 新增: 中止工作流 |

---

## 技术方案

### 1. WorkflowEngine 架构

```
                    MainController
                         |
                    WorkflowEngine
                    /    |    \
               EventBus  |  StateStore
                    |     |     |
         publish/subscribe |  get/set
                    |     |     |
              SubModules  |  状态键
                    (通过事件间接交互)
```

#### 1.1 步骤类型 (6 种)

| 类型 | 说明 | 关键字段 |
|------|------|----------|
| `publish_event` | 发布事件到 EventBus | `event_type`, `params` |
| `wait_event` | 等待指定事件到达 | `event_type`, `filter`, `timeout` |
| `check_state` | 检查 StateStore 条件 | `key`, `expect`, `on_fail`, `fail_message` |
| `module_action` | 调用子模块方法 | `module`, `action` |
| `delay` | 延时等待 | `duration` |
| `tts_notify` | 语音播报通知 | `text` |

#### 1.2 DAG 依赖解析

每个步骤通过 `depends_on` 声明前置依赖, 引擎在执行前:
1. 构建依赖图 (有向图)
2. DFS 环检测 -- 拒绝循环依赖的工作流定义
3. 拓扑排序 -- 按层级并行执行无依赖的步骤

```
示例: emergency_stop (紧急停止)

  stop_chassis ─────┐
                    ├──> tts_notify ("已紧急停止")
  stop_follow  ─────┘

  stop_chassis 和 stop_follow 无相互依赖, 可并行执行
  tts_notify 依赖两者都完成后才执行
```

#### 1.3 执行状态机

```
  IDLE ──(execute)──> RUNNING ──(all steps done)──> COMPLETED
                        |                              |
                        ├──(step failed)──> FAILED     |
                        |                              |
                        └──(abort)──> ABORTED          |
                                                       |
  所有终态自动回到 IDLE, 等待下一次执行 <──────────────┘
```

步骤状态: `pending` -> `running` -> `completed` / `failed` / `skipped` / `timeout`

#### 1.4 工作流定义格式

```json
{
    "id": "follow_person",
    "name": "人员跟随",
    "description": "启动摄像头和跟随模块, 跟随检测到的人员",
    "trigger": "跟着我",
    "category": "behavior",
    "steps": [
        {
            "id": "check_camera",
            "type": "check_state",
            "key": "hal.camera.available",
            "expect": true,
            "on_fail": "abort",
            "fail_message": "摄像头不可用"
        },
        {
            "id": "notify_start",
            "type": "tts_notify",
            "depends_on": ["check_camera"],
            "text": "好的, 我来跟着你"
        },
        {
            "id": "start_follow",
            "type": "publish_event",
            "depends_on": ["check_camera"],
            "event_type": "FollowStartEvent",
            "params": {}
        }
    ]
}
```

### 2. 事件定义 (7 个事件类)

位于 `src/core/pub/event/workflow.py`:

| 事件类 | 字段 | 触发时机 |
|--------|------|----------|
| `WorkflowStartedEvent` | workflow_id, workflow_name, total_steps, trigger | 工作流开始执行 |
| `WorkflowStepEvent` | step_id, step_type, step_index, status, detail, elapsed_ms | 步骤状态变更 |
| `WorkflowCompletedEvent` | workflow_id, total_elapsed_ms, steps_completed, steps_total | 工作流成功完成 |
| `WorkflowErrorEvent` | workflow_id, step_id, error_type, message | 步骤执行出错 |
| `WorkflowAbortedEvent` | workflow_id, reason, aborted_at_step | 工作流被中止 |
| `WorkflowExecuteRequestEvent` | workflow_id, trigger, params_override | 请求执行工作流 |
| `WorkflowAbortRequestEvent` | reason | 请求中止工作流 |

`trigger` 取值: `manual` / `voice` / `api`

`error_type` 取值: `step_failed` / `timeout` / `aborted` / `precondition_failed` / `invalid_definition`

### 3. 状态键定义 (10 个)

位于 `src/core/pub/states/workflow.py`:

| 状态键 | 类型 | 说明 |
|--------|------|------|
| `workflow.initialized` | bool | 引擎是否已初始化 |
| `workflow.running` | bool | 是否有工作流正在运行 |
| `workflow.current_id` | str | 当前运行的工作流 ID |
| `workflow.current_name` | str | 当前运行的工作流名称 |
| `workflow.current_step` | str | 当前执行中的步骤 ID |
| `workflow.steps_completed` | int | 已完成步骤数 |
| `workflow.steps_total` | int | 总步骤数 |
| `workflow.status` | str | 引擎状态 (idle/running/completed/failed/aborted) |
| `workflow.registered_count` | int | 已注册工作流总数 |
| `workflow.execution_count` | int | 历史执行次数 |

---

## 接口设计

### 1. REST API

#### GET /api/event_types (增强)

返回所有事件类型及其完整元数据:

```json
{
    "event_types": [
        {
            "name": "ChassisMoveEvent",
            "module": "core.pub.event.hardware",
            "category": "hardware",
            "description": "底盘运动控制事件",
            "fields": [
                {
                    "name": "linear_speed",
                    "type": "float",
                    "default": 0.0,
                    "description": "线速度 (m/s)",
                    "range": [-1.0, 1.0]
                }
            ]
        }
    ]
}
```

#### GET /api/event_flow

返回模块-事件订阅拓扑数据, 用于前端绘制关系图:

```json
{
    "modules": [
        {"id": "controller", "name": "ChassisController", "type": "submodule"},
        {"id": "person_follower", "name": "PersonFollower", "type": "submodule"}
    ],
    "edges": [
        {
            "source": "controller",
            "target": "ChassisMoveEvent",
            "event_type": "ChassisMoveEvent",
            "direction": "subscribe"
        },
        {
            "source": "person_follower",
            "target": "FollowStartEvent",
            "event_type": "FollowStartEvent",
            "direction": "subscribe"
        }
    ],
    "event_nodes": {
        "ChassisMoveEvent": {"subscribers": 1, "module": "core.pub.event.hardware"}
    }
}
```

#### GET /api/workflows

```json
{
    "workflows": [
        {
            "id": "follow_person",
            "name": "人员跟随",
            "description": "启动摄像头和跟随模块, 跟随检测到的人员",
            "trigger": "跟着我",
            "category": "behavior",
            "step_count": 3
        }
    ]
}
```

#### GET /api/workflows/{workflow_id}

返回工作流详情, 包含完整步骤定义 (格式同技术方案中的工作流定义示例)。
404 表示工作流不存在。

#### GET /api/workflows/running

```json
{
    "running": true,
    "status": "running",
    "workflow_id": "follow_person",
    "workflow_name": "人员跟随",
    "steps": {
        "check_camera": "completed",
        "notify_start": "running",
        "start_follow": "pending"
    },
    "log": [
        {"step_id": "check_camera", "status": "completed", "elapsed_ms": 12, "timestamp": 1742563200.0}
    ]
}
```

#### POST /api/workflows/{workflow_id}/execute

触发执行指定工作流。需要认证, 有速率限制。

```json
// 成功
{"success": true, "message": "Workflow 'follow_person' started"}
// 失败 (已有工作流运行)
{"error": "Workflow 'emergency_stop' is already running"}
```

#### POST /api/workflows/abort

中止当前运行的工作流。需要认证, 有速率限制。

```json
{"success": true, "message": "Workflow aborted"}
```

### 2. WebSocket 工作流命令

通过现有 WebSocket 连接发送工作流控制命令:

```json
// 执行工作流
{"action": "workflow_execute", "workflow_id": "follow_person"}

// 中止工作流
{"action": "workflow_abort"}
```

工作流事件通过 WebSocket 实时推送:

```json
{
    "type": "event",
    "data": {
        "event_type": "WorkflowStepEvent",
        "step_id": "check_camera",
        "status": "completed",
        "elapsed_ms": 12
    }
}
```

---

## 预设工作流

`config/workflows.json` 中预置 8 个工作流, 覆盖常用场景:

### 行为类 (behavior)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `follow_person` | 人员跟随 | 跟着我 | check_camera -> tts_notify + start_follow | 检查摄像头 -> 语音提示 + 发布 FollowStartEvent |
| `stop_follow` | 停止跟随 | 别跟了 | stop_follow -> tts_notify | 发布 FollowStopEvent -> 语音提示 |

### 导航类 (navigation)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `obstacle_avoid` | 避障模式 | 打开避障 | check_lidar -> enable_lidar -> set_mode -> tts_notify | 检查 LiDAR -> 启用数据流 -> 切换模式 -> 语音提示 |
| `line_following` | 巡线模式 | 开始巡线 | check_camera -> tts_notify | 检查摄像头 -> 语音提示 |

### 视觉类 (vision)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `object_tracking` | 目标追踪 | 追踪红色 | check_camera -> start_tracking + tts_notify | 检查摄像头 -> 发布 TrackingStartEvent + 语音提示 |

### 安全类 (safety)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `emergency_stop` | 紧急停止 | 紧急停止 | stop_chassis + stop_follow -> tts_notify | 并行停止底盘和跟随 -> 语音提示 |

### 系统类 (system)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `self_check` | 系统自检 | 系统自检 | check_motor -> check_camera -> check_mic -> check_speaker -> report | 依次检查所有硬件设备 -> 汇报结果 |

### 交互类 (interaction)

| ID | 名称 | 触发词 | 步骤 | 说明 |
|----|------|--------|------|------|
| `voice_interaction` | 语音交互 | 开始对话 | check_mic -> tts_notify | 检查麦克风 -> 语音提示 |

---

## 前端增强

### 1. 事件拓扑图 (Event Topology)

新增独立页面, 展示模块与事件的订阅/发布关系:
- 调用 `GET /api/event_flow` 获取拓扑数据
- SVG 渲染: 模块节点 (矩形) + 事件节点 (圆角) + 有向边
- 模块节点网格布局, 事件节点自动排列
- 边线带箭头标记, 区分发布/订阅方向
- 侧边栏统计: 模块数量、事件数量、订阅关系数

### 2. 工作流面板 (Workflows)

新增独立页面, 提供工作流的浏览、可视化和操作:

#### 工作流列表
- 按 category 分组展示 (behavior/navigation/vision/safety/system/interaction)
- 显示名称、描述、触发词、步骤数
- 点击切换详情和 DAG 图

#### DAG 可视化
- 拓扑分层排列步骤节点
- 节点颜色按步骤类型区分:
  - `publish_event` -- 蓝色 (#3b82f6)
  - `wait_event` -- 琥珀色 (#f59e0b)
  - `check_state` -- 绿色 (#10b981)
  - `module_action` -- 紫色 (#8b5cf6)
  - `delay` -- 灰色 (#6b7280)
  - `tts_notify` -- 粉色 (#ec4899)
- 依赖边用曲线连接, 显示执行顺序
- 运行时实时更新节点状态 (pending/running/completed/failed)

#### 操作按钮
- "执行" -- 调用 `POST /api/workflows/{id}/execute`
- "中止" -- 调用 `POST /api/workflows/abort`
- 运行中显示进度和日志

### 3. 事件发布增强 (Enhanced Event Publisher)

改进现有事件发布功能:
- 事件类型按 category 分组 (hardware/lifecycle/workflow/errors 等)
- 搜索过滤 -- 输入关键字快速定位事件类型
- 字段描述 -- 每个字段显示类型、默认值、取值范围说明
- 表单自动生成 -- 选择事件类型后根据字段元数据动态生成输入表单

### 4. 事件详情检查器 (Event Detail Inspector)

在事件列表中点击任意事件, 弹出详情弹窗:
- 完整事件数据 (所有字段值)
- 事件元信息 (source, event_id, timestamp)
- 格式化 JSON 展示

---

## 文件变更清单

| 操作 | 文件 | 说明 |
|------|------|------|
| 新建 | `src/core/WorkflowEngine.py` | 工作流引擎核心实现 |
| 新建 | `src/core/pub/event/workflow.py` | 7 个工作流事件类 |
| 新建 | `src/core/pub/states/workflow.py` | 10 个工作流状态键 |
| 新建 | `config/workflows.json` | 8 个预设工作流定义 |
| 修改 | `src/core/MainController.py` | 初始化 WorkflowEngine, 传递依赖 |
| 修改 | `src/core/MonitorAPI.py` | 新增工作流 API + event_flow + event_types 增强 |
| 修改 | `src/web/index.html` | 新增事件拓扑页和工作流页 |
| 修改 | `src/web/css/style.css` | 工作流 DAG、拓扑图、弹窗样式 |
| 修改 | `src/web/js/app.js` | 工作流面板 + 事件拓扑 + 事件详情 + 发布增强 |
| 新建 | `doc/idea/v1_8_0_workflow_engine.md` | 本文件 |
