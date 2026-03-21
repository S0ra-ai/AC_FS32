# AC_FS32 系统架构文档

> **版本**: v1.25.0  
> **更新**: 2026/03/21  
> 本文档描述 AC_FS32 智能机器人控制系统的整体架构、核心组件和数据流。

---

## 目录

- [用户交互场景](#用户交互场景)
- [1. 系统概述](#1-系统概述)
- [2. 核心组件](#2-核心组件)
- [3. 启动流程](#3-启动流程)
- [4. 子模块生命周期](#4-子模块生命周期)
- [5. 事件系统](#5-事件系统)
- [6. 硬件抽象层 (HAL)](#6-硬件抽象层-hal)
- [7. LLM 架构](#7-llm-架构)
- [8. 监控服务 (MonitorAPI)](#8-监控服务-monitorapi)
- [9. 工作流引擎 (WorkflowEngine)](#9-工作流引擎-workflowengine)
- [10. 语音交互与人员跟随](#10-语音交互与人员跟随)
- [11. 语义处理流水线](#11-语义处理流水线)
- [12. 音效系统](#12-音效系统)
- [13. 校准系统](#13-校准系统)
- [14. 视觉算法库](#14-视觉算法库)
- [15. 部署工具](#15-部署工具)
- [16. 四足平台(小狗)](#16-四足平台小狗)
- [17. 仰卧起坐计数 (situp_counter)](#17-仰卧起坐计数-situp_counter)
- [18. 音频子系统修复 (v1.7.1)](#18-音频子系统修复-v171)
- [19. 唤醒词反馈机制 (v1.7.2)](#19-唤醒词反馈机制-v172)
- [20. 核心代码审计修复 (v1.25.0)](#20-核心代码审计修复-v1250)

---

## 用户交互场景

<p align="center">
  <img src="diagrams/user_scenario.svg" alt="用户交互场景" width="100%"/>
</p>

> [在 draw.io 中编辑](diagrams/user_scenario.drawio)

展示居家环境下视障辅助机器人的端云协同交互场景, 包括语音对话、摄像头监控、远程辅助 APP 等。

---

## 1. 系统概述

AC_FS32 是一个**事件驱动、模块化**的智能机器人控制系统，运行于树莓派 (Raspberry Pi 4B+) 或 Windows 开发机上。

### 核心设计原则

| 原则 | 说明 |
|------|------|
| **松耦合** | 子模块通过 EventBus 通信，无直接依赖 |
| **发布-订阅** | 所有模块间通信基于事件总线 |
| **硬件抽象** | HAL 层屏蔽平台差异（Linux/Windows） |
| **可热重载** | 子模块支持运行时重启，配置可动态加载 |
| **模块化** | 业务逻辑全部封装在 `src/sub/` 子模块中 |

---

## 2. 核心组件

### 2.1 组件概览

| 组件 | 文件 | 职责 |
|------|------|------|
| **MainController** | `core/MainController.py` | 系统编排中心，管理生命周期与硬件初始化 |
| **EventBus** | `core/EventBus.py` | 事件总线，发布-订阅模式的核心通信机制 |
| **StateStore** | `core/StateStore.py` | 轻量键值存储，跨模块状态共享 |
| **DataBuffer** | `core/DataBuffer.py` | 重型数据缓冲（图片、音频段等），需显式释放 |
| **StreamChannel** | `core/StreamChannel.py` | 实时数据流通道，每订阅者独立队列 |
| **ConfigManager** | `core/ConfigManager.py` | JSON 配置加载/缓存/版本迁移 |
| **ModelManager** | `core/ModelManager.py` | AI 模型注册/路径解析/加载管理 |
| **MonitorAPI** | `core/MonitorAPI.py` | FastAPI + WebSocket 监控服务 |
| **WorkflowEngine** | `core/WorkflowEngine.py` | 任务编排引擎，DAG 工作流执行 |

### 2.2 组件交互图

<p align="center">
  <img src="diagrams/architecture.svg" alt="系统架构总览" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/architecture.drawio)

### 2.3 数据流向

<p align="center">
  <img src="diagrams/event_driven.svg" alt="事件驱动通信模型" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/event_driven.drawio)

---

## 3. 启动流程

<p align="center">
  <img src="diagrams/startup_sequence.svg" alt="启动序列" width="820">
</p>

> [📐 在 draw.io 中编辑](diagrams/startup_sequence.drawio)

### 3.1 CLI 启动模式

`main.py` 支持三种启动模式，通过命令行参数选择：

<p align="center">
  <img src="diagrams/cli_modes_flow.svg" alt="CLI 启动模式流程图" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/cli_modes_flow.drawio)

```
main.py
  ├── 无参数 → 正常模式（完整启动，进入事件循环）
  ├── --init → 初始化模式（依赖检查 + 模型下载，不启动事件循环）
  │     └── --enable-reset-env → 附加：强制从 .env 重新导入配置
  └── --test {tts,asr,controller,all} → 测试模式（启动 TestRunner，逐项执行硬件测试）
```

**正常模式**：初始化核心组件 → Logger → ConfigManager/ModelManager → HAL → 子模块 → Monitor → 事件循环。

**初始化模式 (`--init`)**：
1. 检查 11 个关键依赖包（numpy, cv2, torch, torchaudio, whisper, piper-tts, onnxruntime, mediapipe, pyaudio, sounddevice, soundfile）
2. 通过 ModelManager 下载/验证 AI 模型
3. 完成后直接退出，不启动事件循环

> **独立模型工具** (v1.13.0)：`scripts/install_models.py` 提供统一的模型下载/验证 CLI，支持 `--status`、`--only`、`--verify` 参数，绕过 HAL 导入链独立运行。

> **模型下载源策略** (v1.15.0)：COS 为默认下载源 (国内加速), 使用 `--prefer-original` 跳过 COS, 可用性不足时自动回退到原始源 (GitHub/HuggingFace)。

> **COS 认证方式**：项目所有者使用 `.pri-tools/SecretKey.csv`; 协作者通过 `--secret-id` / `--secret-key` 参数传入凭证。

**测试模式 (`--test`)**：
1. 启动最小核心组件（EventBus, StateStore, DataBuffer, StreamChannel）
2. 初始化 Logger + HAL
3. 根据测试项执行 TestRunner：
   - `tts`：加载 TTS 子模块 → 播放测试短语
   - `asr`：加载 ASR 子模块 → 录音识别
   - `controller`：加载底盘子模块 → 前进/后退/左转/右转各 1.5s
   - `all`：依次执行全部测试

---

## 4. 子模块生命周期

### 4.1 SubModule 基类

所有业务子模块继承自 `core.init.submod.SubModule`，统一生命周期管理。

```python
class SubModule:
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        ...

    # ── 生命周期方法（子类必须实现）──
    def initialize(self, **kwargs):   # 初始化：加载配置、订阅事件
    def shutdown(self):               # 关闭：释放资源、取消订阅
    def restart(self, **kwargs):      # 重启：保存配置→关闭→重新初始化

    # ── 辅助方法（基类提供）──
    def get_hal_device(device_type)   # 获取 HAL 设备
    def get_config_manager()          # 获取配置管理器
    def get_model_manager()           # 获取模型管理器
    def get_platform()                # 获取平台类型 (0/1/2)
    def handle_error(e, fatal=False)  # 错误处理
    def is_initialized()              # 检查初始化状态

    # ── 配置管理 ──
    def _load_config(config_name, overrides, defaults)
    def _save_config_to_store()
    def _load_config_from_store()
    def get_config()
```

### 4.2 生命周期流程

<p align="center">
  <img src="diagrams/submodule_lifecycle.svg" alt="SubModule 生命周期" width="600">
</p>

> [📐 在 draw.io 中编辑](diagrams/submodule_lifecycle.drawio)

### 4.3 错误处理

```python
# 非致命错误：记录日志 + 发布 SubmoduleErrorEvent
self.handle_error(e, fatal=False)

# 致命错误：发布 FatalSubsystemErrorEvent → MainController 决策（重启/降级）
self.handle_error(e, fatal=True)
```

非致命错误通过 `SubmoduleErrorEvent` 广播，监控系统和其他模块可以订阅感知。
致命错误通过 `FatalSubsystemErrorEvent` 升级到主控，触发模块或系统级重启。

### 4.4 模型容错与自动修复 (v1.16.0)

系统启动时自动检测已注册模型的文件完整性，缺失时尝试从 COS 源自动下载：

```
initialize_models()
  ├─ discover_and_register_models()   # 扫描 model_* 包
  ├─ _verify_and_autoinstall_models() # 逐个验证 → 缺失自动安装
  └─ MODEL_REGISTRY.initialize_all()  # 初始化所有模型
```

**容错原则：**
- 模型缺失不阻塞系统启动，标记为降级运行
- 子模块在 `initialize()` 中检测模型可用性（如 NanoTracker 的 `_model_available` 标志）
- 运行时请求使用不可用的模型时，发布 `SubmoduleErrorEvent` 而非崩溃

---

## 5. 事件系统

### 5.1 Event 基类

```python
@dataclass
class Event:
    source: str = "unknown"      # 事件来源模块
    event_id: str = field(...)   # UUID 唯一标识
    timestamp: float = field(...)# Unix 时间戳
```

所有自定义事件继承自 `Event`，字段必须提供默认值。

### 5.2 发布/订阅

```python
# 订阅事件
event_bus.subscribe(ChassisMoveEvent, self._on_move)

# 发布事件
event_bus.publish(ChassisMoveEvent(linear_speed=0.3, angular_speed=0.0))

# 取消订阅
event_bus.unsubscribe(ChassisMoveEvent, self._on_move)
```

### 5.3 事件继承

EventBus 支持事件继承：订阅父类事件会自动接收所有子类事件。

```python
@dataclass
class HardwareEvent(Event): ...

@dataclass
class MotorErrorEvent(HardwareEvent):
    motor_id: int = 0

# 订阅 HardwareEvent 会收到 MotorErrorEvent
event_bus.subscribe(HardwareEvent, handler)
```

通过 MRO（方法解析顺序）遍历实现，同一 handler 不会重复调用。

### 5.4 事件定义规范

- 公共事件：`core/pub/event/` （lifecycle、hardware、errors、vision、behavior）
- 模块私有事件：`sub/<module>/events.py`
- 命名：`CamelCase` + `Event` 后缀

### 5.5 核心事件流转 (v1.16.0)

**生命周期事件** — MainController 自动发布：

| 事件 | 触发时机 | 用途 |
|------|---------|------|
| `SystemStartingEvent` | `start()` 开始 | 通知系统启动中 |
| `SystemStartedEvent` | `start()` 完成 | 通知系统就绪 |
| `SubmoduleStartedEvent` | 子模块 `initialize()` 后 | 跟踪模块加载 |
| `SubmoduleStoppedEvent` | 子模块 `shutdown()` 后 | 跟踪模块卸载 |
| `SubmoduleErrorEvent` | `handle_error(fatal=False)` | 非致命错误广播 |
| `SystemShutdownRequestEvent` | MonitorAPI `/api/system/shutdown` | 事件驱动优雅关闭 |

**视觉事件链** — NanoTracker 完整事件流：
`TrackingStartEvent` → `TrackingResultEvent` (每帧) → `TrackingLostEvent` / `TrackingStopEvent`

### 5.6 典型事件流

<p align="center">
  <img src="diagrams/event_pipeline.svg" alt="事件驱动流水线" width="820">
</p>

> [📐 在 draw.io 中编辑](diagrams/event_pipeline.drawio)

---

## 6. 硬件抽象层 (HAL)

### 6.1 抽象基类层次

<p align="center">
  <img src="diagrams/hal_hierarchy.svg" alt="HAL 类层次结构" width="820">
</p>

> [📐 在 draw.io 中编辑](diagrams/hal_hierarchy.drawio)

### 6.2 平台自动检测

| 平台 | 摄像头 | 音频 | 电机 | LiDAR |
|------|--------|------|------|-------|
| **Linux/ARM** | V4L2 (`/dev/video0`) | ALSA | 串口 (`/dev/rrc`) | 串口 (`/dev/ldlidar`) |
| **Windows** | DirectShow | PyAudio | COM 端口（开发/模拟） | COM 端口 |

### 6.3 设备访问

```python
# 在 SubModule 中通过基类方法获取
motor = self.get_hal_device("motor")       # MotorDriverBase
camera = self.get_hal_device("camera")     # VideoDevice
mic = self.get_hal_device("microphone")    # AudioInputDevice
speaker = self.get_hal_device("speaker")   # AudioOutputDevice
```

### 6.4 STM32 串口协议

- 协议格式：`0xAA 0x55 Length FuncID Data CRC8`
- 波特率：1,000,000
- 功能：电机控制、PWM/总线舵机、IMU、电池电压、蜂鸣器、LED、RGB、OLED

### 6.5 舵机复位 (v1.12.0)

```python
motor = self.get_hal_device("motor")
if motor and motor.is_connected():
    motor.servo_reset_to_home(duration=1000, home_positions={
        "pwm": [[1, 1500], [2, 1500], [3, 1500], [4, 1500]],
        "bus": [[1, 500], [2, 500], [3, 500], [4, 500]]
    })
```

- `servo_reset_to_home()` 定义在 `MotorDriverBase`，同时复位 PWM 和总线舵机
- `home_positions` 配置位于 `config/hal.json` 的 `motor.home_positions` 字段
- 默认值：PWM 中位 1500us，总线中位 500

---

## 7. LLM 架构

### 7.1 整体结构

<p align="center">
  <img src="diagrams/llm_architecture.svg" alt="LLM 架构" width="820">
</p>

> [📐 在 draw.io 中编辑](diagrams/llm_architecture.drawio)

### 7.2 ActionRegistry

动作注册表通过 `config/llm_agent.json` 的 `action_registry` 字段配置驱动，完整流程见上方 [事件流水线图](#55-典型事件流) 下半部分（ActionRegistry 详细流程）。

支持的动作格式：
- 函数调用：`object_tracking('red')`
- 简单关键字：`stop`、`forward`、`backward`
- RGB 控制：`(255, 0, 0)`

---

## 8. 监控服务 (MonitorAPI)

MonitorAPI 基于 **FastAPI + Uvicorn** 提供嵌入式 Web 监控界面，通过 `config/system.json` 的 `monitor.enabled` 开关控制。

<p align="center">
  <img src="diagrams/monitor_api.svg" alt="MonitorAPI 架构与端点" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/monitor_api.drawio)

### 8.1 架构概览

| 特性 | 说明 |
|------|------|
| REST API | 26 个端点 (20 GET + 5 POST + 1 静态) |
| WebSocket | 2 个通道 (主通道 + 健身通道) |
| 静态前端 | `src/web/` 纯 HTML/JS/CSS，9 页面 Web 控制面板 |
| 事件缓冲 | 最多保留 200 条历史事件 (FIFO 淘汰) |
| 推送频率 | 默认 0.5s，可通过 `monitor.update_interval` 配置 |
| 端口 | 默认 9090，绑定 `0.0.0.0` 支持局域网访问 |
| 性能监控 | 依赖 psutil，未安装时返回零值 |

访问地址：`http://<host>:9090`

### 8.2 配置

```json
// config/system.json
{
  "monitor": {
    "enabled": true,          // 启用/禁用
    "host": "0.0.0.0",        // 绑定地址 (0.0.0.0 = 局域网可访问)
    "port": 9090,             // 端口
    "update_interval": 0.5    // WebSocket 推送间隔 (秒，推荐 0.5~2)
  }
}
```

### 8.3 REST API 端点

#### GET 查询端点

| 路径 | 返回内容 | 说明 |
|------|----------|------|
| `/api/status` | `{type, timestamp, event_subscribers, states, databuffer, streams, event_history, performance}` | 系统概览，WebSocket push_loop 周期性调用 |
| `/api/states` | `{states: {key: value}}` | StateStore 全部键值对 |
| `/api/events` | `{events: [...]}` | 最近 50 条事件历史 (含 handlers 归属) |
| `/api/subscribers` | `{event_type: [handler_name, ...]}` | EventBus 订阅关系图 |
| `/api/subscribers_by_module` | `{module_name: {publishes: [...], subscribes: [...]}}` | 按模块分组的订阅关系 |
| `/api/event_flow` | `{modules: [...], events: [...], links: [...]}` | 模块-事件订阅拓扑图数据 |
| `/api/event_statistics` | `{total_events, error_count, event_type_counts, top_events}` | 事件统计数据 (计数、类型分布、错误率) |
| `/api/databuffer` | `{total_count, items: [{id, metadata, status}]}` | DataBuffer 条目 (前 50 项)，status 为 available/released |
| `/api/streams` | `{name: {running, subscribers, subscriber_details: [{name, queue_size, max_size}]}}` | StreamChannel 统计，含每个订阅者的队列填充率 |
| `/api/performance` | `{cpu_percent, memory_percent, uptime_seconds, memory: {total_mb, used_mb, percent}}` | 性能指标 (需 psutil) |
| `/api/modules` | `{modules: {name: {running, class}}, disabled: [names]}` | 子模块列表 + 已禁用模块 |
| `/api/event_types` | `{event_types: [{name, module, category, description, fields: [{name, type, default, description, range, required, raw_type}], docstring, inheritance, subscriber_count}]}` | 事件类型自省 (增强版)：含分类、描述、字段元数据、继承链、订阅者计数 |
| `/api/hal` | `{devices: {device_name: {available, ...props}}}` | HAL 设备状态 (camera/microphone/speaker/motor_driver/lidar) |
| `/api/configs` | `{configs: {name: {version, ...}}}` | 已加载的配置文件列表 |
| `/api/models` | `{models: {name: {size, path, loaded}}}` | 已注册的模型信息 |
| `/api/workflows` | `{workflows: [{id, name, description, trigger, steps_count}]}` | 已注册工作流列表 |
| `/api/workflows/{id}` | `{id, name, description, trigger, steps: [...], dependencies}` | 工作流详情与步骤定义 |
| `/api/workflows/running` | `{running, workflow_id, workflow_name, status, current_step, steps_completed, steps_total}` | 当前运行中的工作流状态 |
| `/api/export/events` | JSON 文件下载 | 导出事件历史 (Content-Disposition: attachment) |
| `/api/export/state` | JSON 文件下载 | 导出状态键值对 (Content-Disposition: attachment) |
| `/` | HTML 页面 | Web 控制面板入口，自动加载 `src/web/index.html` |

#### POST 控制端点

| 路径 | 请求体 | 说明 |
|------|--------|------|
| `/api/event` | `{"event_type": "EventName", "params": {...}}` | 向 EventBus 发布自定义事件 |
| `/api/module/{action}/{name}` | 无 | 子模块控制。action: `start` (直接调用 .start())、`stop` (直接调用 .stop())、`reload` (发布 SubmoduleReloadRequestEvent) |
| `/api/workflows/{id}/execute` | `{"params": {...}}` (可选) | 执行指定工作流 |
| `/api/workflows/abort` | 无 | 中止当前运行的工作流 |
| `/api/system/shutdown` | 无 | 系统优雅关闭（需 API Key 认证） |

### 8.4 WebSocket 通道

#### `/ws` — 主监控通道

**连接流程**：客户端连接 -> 收到 welcome 消息 -> 服务端 push_loop 每隔 update_interval 推送 system_data -> 实时事件广播。

**服务端推送消息**：

| 消息类型 | 说明 | 频率 |
|----------|------|------|
| `welcome` | 欢迎消息，含 timestamp | 连接时一次 |
| `system_data` | 完整系统状态 (同 /api/status) | 每 update_interval |
| `event` | 实时事件，含 timestamp/type/source/event_id/handlers/字段 | EventBus 触发时即时推送 |
| `ping` | 心跳探测，客户端应回复 pong | 每 ws_ping_interval (默认 30s) |
| `command_result` | 命令执行成功结果，含 result 字段 | 客户端命令成功时 |
| `error` | 错误消息，含 code + message 字段 | 命令失败时 |
| `ack` | 健身命令确认 (仅 /ws/fitness) | 命令接受时 |
| `nak` | 健身命令拒绝，含 reason (仅 /ws/fitness) | 命令拒绝时 |

**error 错误码**：

| code | 触发场景 |
|------|----------|
| `INVALID_JSON` | 客户端发送的消息非合法 JSON |
| `UNKNOWN_COMMAND` | 未知的 command 字段值 |
| `PUBLISH_FAILED` | 事件发布失败 (事件类型不存在或参数错误) |
| `ACTION_FAILED` | 模块控制操作失败 |
| `MESSAGE_TOO_LARGE` | 消息超过 ws_max_message_size (默认 64KB) |

**客户端命令**：

| 命令 | 格式 | 说明 |
|------|------|------|
| `pong` | `{command: "pong"}` | 心跳响应 (收到 ping 后回复) |
| `publish_event` | `{command: "publish_event", event_type: str, params: {}}` | 发布事件 (同 POST /api/event) |
| `module_action` | `{command: "module_action", action: str, module_name: str}` | 模块控制 (同 POST /api/module) |
| `workflow_execute` | `{command: "workflow_execute", workflow_id: str}` | 触发工作流执行 (同 POST /api/workflows/{id}/execute) |
| `workflow_abort` | `{command: "workflow_abort"}` | 中止当前工作流 (同 POST /api/workflows/abort) |

#### `/ws/fitness` — 健身专用通道

独立 WebSocket 通道，仅推送健身相关事件。

**服务端推送消息**：

| 消息类型 | 说明 |
|----------|------|
| `welcome` | 连接欢迎消息 |
| `fitness_update` | 健身事件广播 (SitupCountUpdateEvent/SitupSessionEndEvent/SitupStartEvent/SitupStopEvent) |
| `ack` | 命令确认 (start_exercise/stop_exercise 成功) |
| `nak` | 命令拒绝，含 reason |
| `error` | 错误消息，格式同主通道 |

**客户端命令**：

| 命令 | 格式 | 说明 |
|------|------|------|
| `start_exercise` | `{command: "start_exercise", duration: seconds}` | 发布 SitupStartEvent 开始计数 |
| `stop_exercise` | `{command: "stop_exercise"}` | 发布 SitupStopEvent 停止计数 |

### 8.5 实时事件广播机制

MonitorAPI 使用非轮询的即时广播：

```
EventBus.publish(event)
    |
    v
MonitorAPI._on_any_event()          # EventBus 线程
    |-- 记录到事件历史 (max 200, FIFO)
    |-- 附加 handlers 信息 (哪些处理器订阅了此事件)
    |-- asyncio.run_coroutine_threadsafe()   # 跨线程安全调用
            |
            v
    _broadcast_to_clients()         # asyncio 事件循环线程
        |-- 广播到所有 /ws 客户端
        |-- 如果是健身事件，同时广播到 /ws/fitness 客户端
```

线程安全通过锁 + `asyncio.run_coroutine_threadsafe()` 保证 EventBus 线程与 asyncio 事件循环线程间的安全通信。

### 8.6 事件类型自省引擎 (v4.0 增强)

`/api/event_types` 端点自动扫描所有 Event dataclass 子类：

1. 遍历 Event.__subclasses__() 递归查找所有事件类
2. 提取 dataclass 字段定义 (name, type, default, description, range, required, raw_type)
3. 将 Python 类型简化为前端友好字符串 (int/float/bool/str/list/dict)
4. 检查该事件类型是否有 EventBus 订阅者，返回 subscriber_count
5. 提取事件 category (按模块分组: lifecycle/hardware/workflow 等)
6. 提取事件 description 和 docstring
7. 构建 inheritance 继承链 (如 WorkflowStartedEvent -> Event)

前端利用此自省数据**自动生成事件发布表单**，根据字段类型渲染不同控件 (布尔->复选框, 数值->数字输入, 列表/字典->JSON 文本框)。v4.0 增强后，表单字段额外显示描述文本、取值范围和必填标记。

### 8.7 HAL 设备自省

`/api/hal` 端点探测 MainController 上的硬件设备实例：

| 设备 | 探测属性 | 返回字段 |
|------|----------|----------|
| camera | `mc.camera` | available, device, resolution, fps, running |
| microphone | `mc.microphone` | available, device, sample_rate, running |
| speaker | `mc.speaker` | available, device, sample_rate, running |
| motor_driver | `mc.motor_driver` | available, device, baudrate, connected |
| lidar | `mc.lidar` | available, type, device, baudrate |

设备不存在时返回 `{available: false}`。

### 8.8 Web 控制面板 (9 页)

#### Dashboard (仪表盘) — 默认页

- 4 列指标卡片：事件类型数 / 处理器数 / 状态键数 / DataBuffer 条目数
- CPU/内存使用率进度条
- 左面板：StreamChannel 列表 (名称/订阅者数/运行状态)
- 右面板：最近 15 条事件 (时间戳/事件类型/来源)
- 运行时长 HH:MM:SS 显示
- 侧边栏底部显示平台类型 (测试平台/小车 Ackermann/小狗 Quadruped)

#### Events (事件流)

- 实时事件流 (最多保留 500 条前端内存)
- 增强事件类型选择器：按 category 分组、搜索过滤
- 自动滚动开关
- 右侧面板：事件订阅关系可视化 (事件类型 -> 处理器列表)
- 每条事件显示：时间戳、事件类型、来源、详细字段、处理器链
- 事件详情检视器 (点击事件弹出模态框，显示完整数据、支持复制和作为模板重新发布)

#### Data Pipeline (数据管线)

- StreamChannel 可视化：通道卡片，显示运行状态、订阅者数
  - 每个订阅者的队列填充率进度条 (queue_size/max_size)
  - 颜色编码：<=50% 正常 / 50-80% 警告 / >80% 危险
- DataBuffer 状态：总数/可用数、条目 ID、状态标签、元数据标签

#### States (系统状态)

- StateStore 键值对表格，按键名字母排序
- 搜索过滤框 (按键名实时过滤)

#### Modules (子模块管理)

- 模块卡片网格：名称、运行状态、类名
- 操作按钮：启动 (start) / 停止 (stop) / 重载 (reload)
- 已禁用模块灰色显示

#### Control (控制面板)

- **底盘控制**：D-Pad 五键方向盘 (前/后/左/右/停)，速度滑杆 (0.1~0.6 m/s，步长 0.05，默认 0.3，持久化到 localStorage)
- **外设控制**：蜂鸣器 (1000Hz, 0.5s)、LED 开/关、RGB 红/绿/关
- **快捷指令**：紧急停止、人员跟随启停、颜色追踪 (红/绿) 启停
- **事件发布**：下拉选择事件类型 (按分类分组、搜索过滤) -> 自动生成字段表单 (含描述、取值范围、必填标记) -> 发布 (无订阅者的事件类型会标注警告)

#### Hardware (硬件状态)

- 5 个设备卡片 (摄像头/麦克风/扬声器/电机驱动/LiDAR)
- 设备图标 + 在线/离线状态指示
- 在线设备显示全部属性 (device, resolution, fps, baudrate, type 等)

#### Event Topology (事件拓扑)

- SVG 模块-事件流向图：可视化模块之间的事件订阅与发布关系
- 数据来源：`/api/event_flow` 端点

#### Workflows (工作流面板)

- 工作流卡片列表：显示所有已注册工作流 (名称、描述、触发方式、步骤数)
- DAG 步骤可视化：展示工作流内各步骤的依赖关系图
- 操作按钮：执行 (execute) / 中止 (abort)
- 实时状态：当前运行工作流的进度、当前步骤、完成/总步骤数

### 8.9 连接管理

- 主通道 `/ws` 和健身通道 `/ws/fitness` 客户端独立跟踪
- 线程安全：锁保护多线程访问 (EventBus 线程 + asyncio 线程)
- 优雅关闭：服务停止时以 code 1001 关闭所有客户端连接

### 8.10 安全配置 (v3.0)

Monitor v3.0 新增多层安全机制，通过 `config/system.json` 的 `monitor` 段配置:

**CORS 跨域控制**:
```json
"cors_origins": ["*"]
```
- 默认允许所有源 (局域网部署场景)
- 生产环境建议限制为前端实际地址，如 `["http://192.168.1.100:9090"]`

**API Key 认证**:
```json
"api_key": "your-secret-key"
```
- 设置后所有 POST 端点需携带 `Authorization: Bearer <key>` 请求头
- GET 端点 (只读查询) 不需要认证
- 也支持 URL 参数传递: `?key=your-secret-key` (调试用)
- 设为 `null` 表示不启用认证 (默认)

**速率限制**:
```json
"rate_limit": 10.0
```
- 每个客户端 IP 独立的令牌桶，单位: 次/秒
- 突发容量为 rate_limit * 2 (默认 20 次突发)
- 超限返回 HTTP 429

**WebSocket 安全**:
```json
"ws_ping_interval": 30.0,
"ws_max_message_size": 65536
```
- 心跳: 服务端每 30 秒发送 `{"type": "ping"}`, 客户端需回复 `{"command": "pong"}`
- 消息大小: 单条 WebSocket 消息最大 64KB, 超限返回错误消息
- 超大事件历史自动裁剪 (内存估算 > 1MB 时丢弃最旧 25%)

**输入校验** (POST /api/event):
- `event_type`: 字符串, 最长 100 字符
- `params`: 字典, 序列化后最大 10KB
- 无效输入返回 HTTP 400 和具体错误信息

### 8.11 自动捕获机制 — 零侵入监控

MonitorAPI 的核心架构优势在于其**完全解耦的自动捕获机制**，子模块开发者无需编写任何监控相关代码即可获得全面的运行时可观测性。

**工作原理**：

MonitorAPI 启动时通过 EventBus 的**基类订阅**机制，订阅 `Event` 基类，从而自动接收所有事件：

```python
# MonitorAPI 内部实现（子模块开发者无需关心）
event_bus.subscribe(Event, self._on_any_event)   # 订阅 Event 基类 = 捕获所有事件
```

由于 EventBus 支持事件继承（订阅父类会收到所有子类事件），这一行订阅即可捕获系统中发布的**全部事件**，无需逐一注册。

**自动捕获范围**：

| 数据源 | 捕获方式 | 前端展示 |
|--------|----------|----------|
| EventBus 事件 | 基类订阅 `Event`，所有事件自动捕获 | Events 页实时流 + WebSocket 即时推送 |
| StateStore 状态 | 周期性轮询 (`/api/states`) | States 页表格 + Dashboard 概览 |
| DataBuffer 条目 | 周期性轮询 (`/api/databuffer`) | Data Pipeline 页可视化 |
| StreamChannel 统计 | 周期性轮询 (`/api/streams`) | Data Pipeline 页队列填充率 |
| HAL 设备状态 | 按需查询 (`/api/hal`) | Hardware 页设备卡片 |

**对子模块开发者的意义**：

- ✅ **零代码集成**：只要通过 `event_bus.publish()` 发布事件，MonitorAPI 自动捕获并转发给前端
- ✅ **零导入依赖**：子模块代码中无需 `import` 任何 MonitorAPI 相关模块
- ✅ **零配置负担**：监控功能由 `config/system.json` 的 `monitor.enabled` 统一控制，子模块无感知
- ✅ **完全解耦**：MonitorAPI 作为纯粹的观察者，不影响任何业务逻辑的执行

```
子模块代码                          MonitorAPI (自动)
─────────                          ─────────────────
event_bus.publish(MyEvent())  ──→  _on_any_event() 捕获
                                       │
state_store.set("key", val)        周期性轮询读取
                                       │
                                       ▼
                                  WebSocket 广播 → 前端仪表盘
```

> **设计理念**：MonitorAPI 遵循**观察者模式**，是系统中唯一的"全局事件侦听器"。这保证了业务模块与监控模块之间的单向依赖——监控依赖业务事件，但业务永远不依赖监控。即使 `monitor.enabled=false`，系统行为完全不受影响。

---

## 9. 工作流引擎 (WorkflowEngine)

WorkflowEngine 是**核心组件** (非子模块)，提供 DAG 任务编排能力，由 MainController 在子模块加载完成后实例化。

### 9.1 架构概览

| 特性 | 说明 |
|------|------|
| 位置 | `src/core/WorkflowEngine.py` (~530 行) |
| 实例化 | MainController 子模块加载后创建 |
| 依赖 | 直接访问 EventBus, StateStore, 子模块注册表 |
| 并发模式 | 单工作流模式 (同一时间仅运行一个工作流，确保机器人安全) |
| 配置文件 | `config/workflows.json` |

### 9.2 工作流定义格式

工作流定义在 `config/workflows.json` 中，采用 DAG (有向无环图) 描述步骤间依赖关系：

```json
{
  "workflows": {
    "follow_person": {
      "name": "人员跟随",
      "description": "启动人员跟随模式",
      "trigger": {"type": "voice", "keyword": "跟着我"},
      "steps": [
        {"id": "s1", "type": "check_state", "key": "...", "expected": "..."},
        {"id": "s2", "type": "publish_event", "event": "...", "depends_on": ["s1"]},
        {"id": "s3", "type": "tts_notify", "text": "开始跟随", "depends_on": ["s2"]}
      ]
    }
  }
}
```

### 9.3 步骤类型

| 类型 | 说明 |
|------|------|
| `publish_event` | 向 EventBus 发布指定事件 |
| `wait_event` | 等待指定事件到达 (带超时) |
| `check_state` | 检查 StateStore 中的状态键是否满足预期值 |
| `module_action` | 调用子模块的指定方法 |
| `delay` | 延时等待指定毫秒数 |
| `tts_notify` | 通过 TTS 播报语音通知 |

### 9.4 状态机

```
IDLE  --execute-->  RUNNING  --完成-->  COMPLETED
                      |
                      +--失败-->  FAILED
                      |
                      +--中止-->  ABORTED
```

工作流启动后，引擎按 DAG 拓扑顺序依次执行步骤。所有前置依赖完成后才执行当前步骤。任一步骤失败则整个工作流进入 FAILED 状态。

### 9.5 事件定义

事件类定义在 `core/pub/event/workflow.py`：

| 事件 | 说明 |
|------|------|
| `WorkflowStartedEvent` | 工作流开始执行 |
| `WorkflowStepEvent` | 单个步骤执行完成 |
| `WorkflowCompletedEvent` | 工作流全部步骤完成 |
| `WorkflowErrorEvent` | 工作流执行出错 |
| `WorkflowAbortedEvent` | 工作流被中止 |
| `WorkflowExecuteRequestEvent` | 请求执行工作流 (外部触发) |
| `WorkflowAbortRequestEvent` | 请求中止工作流 (外部触发) |

### 9.6 状态键

状态键定义在 `core/pub/states/workflow.py`：

| 键 | 类型 | 说明 |
|----|------|------|
| `workflow.initialized` | bool | 引擎是否已初始化 |
| `workflow.running` | bool | 是否有工作流正在运行 |
| `workflow.current_id` | str | 当前运行的工作流 ID |
| `workflow.current_name` | str | 当前运行的工作流名称 |
| `workflow.current_step` | str | 当前正在执行的步骤 ID |
| `workflow.steps_completed` | int | 已完成步骤数 |
| `workflow.steps_total` | int | 总步骤数 |
| `workflow.status` | str | 当前状态 (IDLE/RUNNING/COMPLETED/FAILED/ABORTED) |
| `workflow.registered_count` | int | 已注册工作流数量 |
| `workflow.execution_count` | int | 累计执行次数 |

### 9.7 预设工作流

| ID | 名称 | 说明 |
|----|------|------|
| `follow_person` | 人员跟随 | 启动人员跟随模式 |
| `stop_follow` | 停止跟随 | 停止人员跟随 |
| `obstacle_avoid` | 避障 | 启动避障模式 |
| `emergency_stop` | 紧急停止 | 紧急停止所有运动 |
| `object_tracking` | 目标追踪 | 启动目标追踪模式 |
| `line_following` | 巡线 | 启动巡线模式 |
| `self_check` | 自检 | 系统自检流程 |
| `voice_interaction` | 语音交互 | 启动语音交互会话 |

### 9.8 触发方式

工作流可通过以下方式触发：

- **语音触发**：配置 `trigger.keyword`，用户说出关键词后由 InteractionManager 触发 (如 "跟着我" -> follow_person)
- **REST API**：`POST /api/workflows/{id}/execute`
- **WebSocket**：发送 `{command: "workflow_execute", workflow_id: "..."}`
- **事件触发**：发布 `WorkflowExecuteRequestEvent`

---

## 10. 语音交互与人员跟随

### 10.1 语音交互概述

AC_FS32 以**语音作为唯一的用户交互方式**。整个语音交互流水线由 InteractionManager 编排：

<p align="center">
  <img src="diagrams/interaction_flow.svg" alt="多模态交互流程" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/interaction_flow.drawio)

在此基础上，系统提供了**通用语音确认机制**（VoiceConfirmation），使任意子模块能在关键决策点请求用户确认，无需每个模块自行实现 TTS+ASR 流程。

### 10.2 通用语音确认机制

#### 架构

<p align="center">
  <img src="diagrams/voice_confirm_sequence.svg" alt="语音确认时序" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/voice_confirm_sequence.drawio)

#### 事件定义

| 事件 | 文件 | 字段 | 说明 |
|------|------|------|------|
| `VoiceConfirmRequestEvent` | `core/pub/event/interaction.py` | `prompt`, `confirmation_id`, `timeout` | 请求语音确认 |
| `VoiceConfirmResponseEvent` | `core/pub/event/interaction.py` | `confirmation_id`, `confirmed`, `response_text`, `timed_out` | 确认结果 |

#### 关键词匹配

为节省 RPi5 算力，确认对话使用**关键词匹配**（非 LLM）判断用户意图：

| 类型 | 关键词 |
|------|--------|
| **肯定** | 是、好、好的、对、嗯、可以、行、没问题、确认、跟随、开始、继续 |
| **否定** | 不、不要、不是、算了、取消、停、别、不用、不了、停止 |

匹配规则：**否定词优先检查**（避免"好的不要"误判为肯定），都不匹配时默认否定。

### 10.3 人员跟随状态机

PersonFollower 在检测到人和目标丢失超时两个关键节点接入语音确认：

#### 状态定义

| 状态 | 含义 |
|------|------|
| `IDLE` | 空闲，等待指令 |
| `SEARCHING` | 搜索目标中（旋转扫描） |
| `CONFIRMING` | 检测到人，等待用户确认是否跟随 |
| `FOLLOWING` | 正在跟随目标（PID 控制） |
| `LOST` | 目标丢失，短暂等待重新捕获 |
| `CONFIRMING_LOST` | 丢失超时，询问用户是否继续搜索 |

#### 状态转换

<p align="center">
  <img src="diagrams/follower_state_machine.svg" alt="PersonFollower 状态机" width="800">
</p>

> [📐 在 draw.io 中编辑](diagrams/follower_state_machine.drawio)

#### 语音交互场景

| 场景 | 触发条件 | 语音提示 | 用户回应 | 结果 |
|------|----------|----------|----------|------|
| **确认跟随** | SEARCHING 中检测到人 | "我看到前方有一个人，要跟随吗？" | "好的" | 进入 FOLLOWING |
| **拒绝跟随** | 同上 | 同上 | "不要" / 超时 | 回到 IDLE |
| **目标丢失** | FOLLOWING 中目标消失 | "目标丢失了，正在搜索" | — | 进入 LOST，短暂等待 |
| **确认继续搜索** | LOST 状态超时 | "找不到目标了，要继续搜索吗？" | "继续" | 回到 SEARCHING |
| **放弃搜索** | 同上 | 同上 | "算了" / 超时 | 回到 IDLE |
| **重新捕获** | LOST 中重新检测到人 | "重新找到目标，继续跟随" | — | 直接恢复 FOLLOWING |

#### 状态流程图

<p align="center">
  <img src="diagrams/person_follow_voice.svg" alt="人员跟随状态机" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/person_follow_voice.drawio)

### 10.4 InteractionManager 状态扩展

InteractionManager 在原有语音交互流水线基础上新增了 `CONFIRMING` 状态：

```
原有流程:  IDLE → AWAKENED → LISTENING → PROCESSING → RESPONDING → IDLE
新增状态:  任意状态 → 收到 VoiceConfirmRequestEvent → CONFIRMING → TTS → ASR → 关键词匹配 → IDLE
```

当进入 CONFIRMING 状态时：
1. **中断当前交互**（取消多轮对话计时器等）
2. 发起 TTS 播放确认提示语
3. TTS 结束后启动 ASR 监听
4. ASR 返回结果后进行关键词匹配
5. 发布 `VoiceConfirmResponseEvent`，回到 IDLE
6. 若 ASR 超时，发布 `timed_out=True` 的响应

---

## 11. 语义处理流水线

### 11.1 概述

AC_FS32 的语义处理系统在 v2.0 中进行了重大升级，引入了**意图分类**、**前置条件检查**和**执行反馈闭环**，使语音指令处理更加智能和可靠。

### 11.2 流水线架构

<p align="center">
  <img src="diagrams/semantic_pipeline.svg" alt="语义处理流水线" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/semantic_pipeline.drawio)

### 11.3 意图分类

LLM 根据系统提示词将用户输入分为 4 种意图：

| 意图 | 说明 | 处理方式 |
|------|------|----------|
| `question` | 纯问答，不执行动作 | LLM 直接生成回答，通过 TTS 播报 |
| `command` | 执行机器人动作 | 经前置条件检查后，由 ActionDispatcher 分发事件 |
| `calibration` | 硬件校准操作 | 触发 HardwareCalibrationStartEvent，进入校准流程 |
| `config` | 系统配置修改 | 修改唤醒词、切换模式等运行时配置变更 |

### 11.4 前置条件检查

每个注册动作可配置 `preconditions` 字段，在执行前自动检查系统状态：

```json
{
    "preconditions": {
        "description": "需要摄像头已启动",
        "checks": [
            {
                "state_key": "hal.camera.is_open",
                "expected": true,
                "message": "摄像头未启动"
            }
        ]
    }
}
```

检查流程：
1. ActionDispatcher 解析 LLM 输出中的动作
2. 查询 `action_registry` 获取该动作的 `preconditions`
3. 逐项检查 `state_key` 是否等于 `expected` 值
4. 任一检查失败 → TTS 播报 `message` 并中止执行
5. 全部通过 → 动态导入事件类并发布到 EventBus

### 11.5 执行反馈闭环 (ActionResultEvent)

动作执行后，子模块通过 `ActionResultEvent` 报告结果：

```
ActionDispatcher → 发布动作事件 → 目标子模块执行
                                       │
                                       ▼
                              ActionResultEvent(success, message)
                                       │
                                       ▼
                              LLM Agent 接收结果
                              ├── 成功: TTS 确认 + 注入 LLM 对话历史
                              └── 失败: TTS 告警 + 注入 LLM 对话历史（含错误信息）
```

反馈注入 LLM 历史的目的是让后续对话具备上下文，例如用户说"刚才为什么失败了"，LLM 可以基于历史回答。

---

## 12. 音效系统

### 12.1 架构

AC_FS32 提供独立的音效播放系统，与 TTS 语音合成分离，用于播放系统提示音。

```
PlaySoundEvent → AudioPlayer → PyAudio 播放
                     │
                src/data/audio/
                ├── dong.wav        # 通用提示音
                ├── wakeup.wav      # 唤醒确认音
                └── ...
```

### 12.2 使用方式

```python
# 发布音效播放事件
event_bus.publish(PlaySoundEvent(sound_name="wakeup"))
```

音效文件存放在 `src/data/audio/` 目录，支持 WAV 格式。AudioPlayer 通过 PyAudio 直接输出到扬声器设备，不经过 TTS 流水线。

---

## 13. 校准系统

### 13.1 概述

校准系统支持 IMU、摄像头和 LiDAR 三种硬件设备的校准，通过语音指令触发，TTS 全程语音引导。

### 13.2 校准流程

<p align="center">
  <img src="diagrams/calibration_flow.svg" alt="校准系统流程" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/calibration_flow.drawio)

### 13.3 支持的校准类型

| 设备 | 语音指令 | 说明 | 校准结果 |
|------|----------|------|----------|
| IMU | "校准IMU" | 采集静止数据，计算偏差矩阵 | `sensor_matrix` + `bias` → `calibration.json` |
| 摄像头 | "校准摄像头" | 棋盘格标定，计算内参和畸变 | `camera_matrix` + `distortion_coefficients` → `calibration.json` |
| LiDAR | "校准雷达" | 自动配置滤波参数 | `filters` → `calibration.json` |
| 状态查询 | "校准状态" | 查询各设备校准情况 | 通过 TTS 报告 |

### 13.4 事件流

| 事件 | 说明 |
|------|------|
| `HardwareCalibrationStartEvent` | 触发校准，包含 `device_type` 和 `calibration_type` |
| `CalibrationProgressEvent` | 校准进度通知（百分比） |
| `CalibrationCompleteEvent` | 校准完成，包含结果数据 |

---

## 14. 视觉算法库

### 14.1 概述

AC_FS32 提供多种视觉算法子模块，覆盖颜色追踪、巡线、目标跟踪和手势识别等场景。

### 14.2 算法一览

<p align="center">
  <img src="diagrams/vision_algorithms.svg" alt="视觉算法库" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/vision_algorithms.drawio)

| 模块 | 类名 | 算法 | 说明 |
|------|------|------|------|
| `object_tracking` | `ColorTracker` | LAB 色彩空间追踪 + PID 控制 | 将图像转换到 LAB 色彩空间，通过阈值分割提取目标颜色区域，PID 控制偏航和距离 |
| `line_following` | `LineFollower` | 三级加权 ROI 巡线 | 图像分为近/中/远三个 ROI 区域，各区域独立检测线条位置，按权重加权融合计算偏差 |
| `lidar_controller` | `LidarController` | 三模式 LiDAR 控制 | 支持避障（mode=1）、跟随（mode=2）、守卫（mode=3）三种行为模式 |
| `hand_gesture` | `GestureClassifier` | fitLine 方向分类 | 基于 MediaPipe 手部关键点，使用 `cv2.fitLine` 拟合手指方向进行手势分类 |

### 14.3 NanoTrack 目标跟踪

系统通过 ModelManager 注册了 NanoTrack 轻量化跟踪模型：

```python
model_mgr.register_loader("model_nanotrack", loader_func, default_size="sim")
```

NanoTrack 用于单目标实时跟踪，在用户通过颜色追踪锁定目标后，可切换到 NanoTrack 进行持续跟踪，降低光照变化的影响。

---

## 15. 部署工具

### 15.1 概述

`scripts/` 目录提供树莓派一键部署工具，包括 udev 规则、systemd 服务和自动安装脚本。

### 15.2 目录结构

```
scripts/
├── install.sh          # 一键部署脚本（udev + 依赖 + .env + systemd）
├── setup_udev.sh       # udev 规则安装脚本
├── ac_fs32.service     # systemd 服务单元文件
└── rules/              # udev 规则文件
    ├── 99-camera.rules     # 摄像头设备规则
    ├── 99-lidar.rules      # LiDAR 设备规则 → /dev/ldlidar
    ├── 99-mic.rules        # 麦克风设备规则
    └── 99-rrc.rules        # STM32 电机驱动 → /dev/rrc
```

### 15.3 部署流程

```
sudo bash scripts/install.sh
  ├── [1/4] 安装 udev 规则（设备符号链接）
  ├── [2/4] uv sync 安装 Python 依赖
  ├── [3/4] 创建 .env 配置文件
  └── [4/4] 安装 systemd 服务
```

### 15.4 systemd 服务

```ini
[Unit]
Description=AC_FS32 Robot Control System
After=network.target

[Service]
Type=simple
ExecStart=uv run python src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

服务管理命令：

```bash
sudo systemctl enable ac_fs32    # 开机自启
sudo systemctl start ac_fs32     # 启动服务
sudo systemctl status ac_fs32    # 查看状态
sudo systemctl stop ac_fs32      # 停止服务
journalctl -u ac_fs32 -f         # 查看日志
```

---

## 16. 四足平台（小狗）

### 16.1 架构总览

四足平台（PLATFORM_DOG）复用核心框架（EventBus + StateStore + HAL），通过运动学策略模式实现与小车平台的解耦。

```
ChassisController (kinematics_type=quadruped)
    └─ QuadrupedKinematics
         └─ PuppyMotionEngine (封装 puppy_kinematics.so)
              ├─ 步态控制 (8 种预设步态)
              ├─ 姿态控制 (7 种预设姿态)
              ├─ IMU 自平衡 (MPU6050 互补滤波)
              └─ ActionGroupPlayer (30+ 预录动作)
```

### 16.2 硬件映射

| 组件 | 数量 | ID 范围 | 说明 |
|------|------|---------|------|
| 腿部舵机 | 8 | 1-8 | 4 腿 × 2 关节（髋关节 + 膝关节） |
| 机械臂舵机 | 3 | 9-11 | 舵机 9 底座 + 10/11 夹爪 |
| IMU | 1 | — | MPU6050 六轴（加速度 + 陀螺仪） |

### 16.3 运动学策略

`QuadrupedKinematics` 继承 `KinematicsBase`，但与阿克曼策略不同：

- **compute()**: 委托 `PuppyMotionEngine.move(x, y, yaw_rate)`，引擎内部直接驱动舵机，返回空的 `KinematicsResult`
- **compute_odometry()**: 返回零值（无编码器，后续可融合 IMU）
- **init_engine()**: ChassisController 初始化时注入 `motor_driver`，创建引擎实例

### 16.4 PuppyMotionEngine

封装闭源 `puppy_kinematics.so` 库（仅 Linux/ARM 可用），提供：

| 功能 | 方法 | 说明 |
|------|------|------|
| 生命周期 | `start()` / `stop()` | 启动/停止运动引擎 |
| 速度控制 | `move(x, y, yaw_rate)` | 前后、左右、偏航 |
| 姿态控制 | `set_stance(height, pitch, roll, x_shift)` | 机体姿态设置 |
| 预设姿态 | `set_preset_stance(name)` | Stand/LieDown/StandLow 等 |
| 步态切换 | `set_gait(name)` | Fast/Slow/Walk/Trot 等 |
| 自平衡 | `set_self_balancing(enabled)` | IMU 互补滤波补偿 |
| 回归站姿 | `go_home()` | 停止运动并回到默认姿态 |

**Windows 降级**：库不可用时所有方法安全降级为空操作，支持 Windows 开发调试。

### 16.5 动作组系统

`ActionGroupPlayer` 从 SQLite 数据库文件（`.d6ac` / `.d6a`）中回放预录动作序列。

**帧格式**：
- **舵机脉冲模式**（`act[2]` 为 int）：直接设置各舵机脉冲宽度
- **足端 IK 模式**（`act[2]` 为 float）：12 个浮点数 → 4 足 × 3 坐标，通过逆运动学解算

**特性**：
- 后台线程异步播放
- 支持中途取消
- 播放完成发布 `PuppyActionCompleteEvent`
- 30+ 预录动作（sit, wave, bow, push_up, twist 等）

### 16.6 四足专有事件

| 事件 | 说明 |
|------|------|
| `PuppyStanceEvent` | 姿态控制（高度、俯仰、横滚） |
| `PuppyGaitEvent` | 步态切换 |
| `PuppyActionEvent` | 动作组执行 |
| `PuppyActionCompleteEvent` | 动作完成通知 |
| `PuppyGoHomeEvent` | 回归站姿 |
| `PuppyArmEvent` | 机械臂控制 |
| `PuppySelfBalanceEvent` | IMU 自平衡开关 |

### 16.7 配置文件

四足平台使用 `config/controller_quadruped.json`，包含：
- `gaits`: 8 种步态参数（overlap_time, swing_time, clearance_time, z_clearance）
- `stances`: 7 种预设姿态（stand, lie_down, look_down, stand_low 等）
- `legs.servo_map`: 4 腿 × 2 舵机 ID 映射
- `arm`: 机械臂配置（舵机 9-11）
- `self_balancing`: IMU 自平衡参数（update_rate, filter_k2）
- `action_groups_dir`: 动作组文件目录路径

### 16.8 LLM 语音指令

通过 `config/llm_agent.json` 注册四足专属动作：

| 语音指令 | 动作 | 事件 |
|----------|------|------|
| "坐下" | 坐下 | `PuppyActionEvent("sit")` |
| "站起来" | 站立 | `PuppyGoHomeEvent` |
| "招手" | 招手 | `PuppyActionEvent("wave")` |
| "鞠躬" | 鞠躬 | `PuppyActionEvent("bow")` |
| "俯卧撑" | 俯卧撑 | `PuppyActionEvent("push_up")` |
| "快走/慢走" | 步态 | `PuppyGaitEvent(gait_name)` |

---

## 17. 仰卧起坐计数 (situp_counter)

### 17.1 概述

`situp_counter` 子模块为小狗平台提供面向青少年的仰卧起坐自动计数功能，基于 MoveNet Lightning TFLite 姿态检测，通过角度阈值状态机实现计数。

### 17.2 核心架构

```
SitupStartEvent → SitupCounter
                    ├─ MoveNet Lightning TFLite (17 关键点)
                    ├─ 人体朝向检测（左/右自适应）
                    ├─ cos角度阈值 + 3帧去抖状态机
                    ├─ 60s 倒计时 + TTS 鼓励播报
                    └─ SitupSessionEndEvent → MQTT 上报
```

### 17.3 计数算法

| 组件 | 说明 |
|------|------|
| 姿态检测 | MoveNet Lightning TFLite，17 关键点，aarch64 兼容 |
| 角度计算 | 肩-髋-膝关键点 cos 角度 |
| 状态机 | DOWN → UP → DOWN 状态转换，阈值触发 |
| 去抖 | 3帧连续判定，降低误报 |
| 朝向检测 | 初始化阶段自动检测人体朝向（左/右） |

### 17.4 事件流

| 事件 | 说明 |
|------|------|
| `SitupStartEvent` | 开始仰卧起坐（含 duration 参数） |
| `ExerciseStopEvent` | 手动停止运动 |
| `SitupSessionEndEvent` | 计数结束（含 count、duration 数据） |

### 17.5 运动引擎基类

`ExerciseEngine` 抽象基类为未来运动类型预留扩展接口：

```python
class ExerciseEngine(ABC):
    def start(self, **kwargs): ...
    def stop(self): ...
    def process_frame(self, frame): ...
    def get_count(self) -> int: ...
```

未来可扩展：俯卧撑、深蹲、平板支撑等运动类型。

---

## 18. 音频子系统修复 (v1.7.1)

### 18.1 问题描述

TTS 模块输出的音频数据无法正常播放，涉及三个问题：

1. **数据格式不匹配**：Piper TTS 输出 `float32` PCM，但 ALSA 设备期望 `int16`
2. **数据包过大**：整段音频一次性写入 ALSA 缓冲区导致 `overrun`
3. **通道路由错误**：TTS 音频被发布到 `audio_input` StreamChannel（麦克风输入通道），而非 `audio_output`

### 18.2 修复方案

| 问题 | 修复 | 文件 |
|------|------|------|
| float32→int16 | 添加 `(data * 32767).astype(np.int16)` 转换 | `text_to_speech/__init__.py` |
| ALSA overrun | 将音频切割为 4096 字节块逐块写入 | `text_to_speech/__init__.py` |
| 通道错误 | `initialize()` 中通过 `self._main_controller.get_channel("audio_output")` 获取正确通道 | `text_to_speech/__init__.py` |

### 18.3 通道路由架构

```
MainController
  ├── audio_input (StreamChannel)  — 麦克风原始音频 → 唤醒词/ASR 订阅
  └── audio_output (StreamChannel) — TTS 合成音频 → 扬声器播放
                                     ↑
                                     TTS 模块输出（v1.7.1 修复后）
```

> **注意**：所有 SubModule 构造函数默认接收 `audio_input` 通道。需要 `audio_output` 的模块必须在 `initialize()` 中主动调用 `self._main_controller.get_channel("audio_output")`。

---

## 19. 唤醒词反馈机制 (v1.7.2)

### 19.1 概述

唤醒词检测成功后，系统通过 TTS 播放"我在听"确认反馈，提升用户体验。

### 19.2 实现流程

```
用户说唤醒词 → WakeupWord 检测到 → 发布 WakeupWordDetectedEvent
                                        │
                                        ▼
                               InteractionManager 接收
                               ├── 1. 发布 TTSSpeakEvent("我在听")
                               ├── 2. 等待 TTSSpeakCompleteEvent
                               └── 3. 开始 ASR 录音
```

### 19.3 设计要点

- 唤醒确认使用 TTS 而非音效文件（`PlaySoundEvent`），保持语音一致性
- TTS 播放完成后才开始 ASR 录音，避免 TTS 输出被麦克风采集（回声消除）
- 超时保护：若 TTS 播放超过 5 秒未完成，强制进入 ASR 阶段

---

## 20. 核心代码审计修复 (v1.25.0)

> 2026/03/21 完成的全面安全审计，修复 7 项线程安全/资源泄漏/异常处理问题。

### 20.1 ConfigManager 单例线程安全

**问题**: `__init__` 中 `_initialized` 检查未在锁保护内，两线程可同时通过检查导致重复初始化。

**修复**: 将 `__init__` 全部逻辑移入 `with cls._lock:` 块，确保只有一个线程执行初始化。

```python
def __init__(self):
    with self._lock:          # 锁保护
        if self._initialized:  # 双重检查
            return
        # ... 初始化 ...
        self._initialized = True
```

### 20.2 串口协议健壮性 (motor_driver)

**帧长度上限**: `_parse_byte` 在 LENGTH 阶段增加 200 字节上限检查，畸形包（长度字段被噪声篡改）不再导致无限 append 耗尽内存。

**写入异常处理**: `_buf_write` 中 `self._port.write()` 增加 try/except，串口断开时记录错误而非崩溃。

### 20.3 音频子系统异常可见性 (hal_win/sound.py)

**问题**: AudioInput/AudioOutput 的 close()/dispose() 中 6 处 `except Exception: pass` 静默吞掉错误，硬件问题无法排查。

**修复**: 全部改为 `except Exception as e: logger.warning(...)` 记录异常。

### 20.4 子模块视频通道清理

**问题**: `hand_gesture._stop_recognizing()` 和 `fall_detection._stop_detection()` 仅在 `_recognizing`/`_detecting` 标志为 True 时才尝试取消视频订阅。若标志因异常未正确设置，会导致订阅泄漏。

**修复**: 移除标志前置条件，始终尝试 `video_channel.unsubscribe()`，并包裹 try/except 防止异常传播。同样修复 `llm_agent.shutdown()` 的 unsubscribe。

### 20.5 融合线程优雅关闭 (perception_fusion)

**增强**: `_stop_fusion_loop()` 在 `join(timeout=2.0)` 后检查线程是否仍存活，记录警告日志辅助排查。
