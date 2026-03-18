# AC_FS32 系统架构文档

> 本文档描述 AC_FS32 智能机器人控制系统的整体架构、核心组件和数据流。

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

### 2.2 组件交互图

```
                        ┌─────────────────────────────┐
                        │       MainController         │
                        │   (生命周期 & 编排中心)       │
                        │                              │
                        │  ┌─────────┐ ┌────────────┐  │
                        │  │ Config  │ │  Model     │  │
                        │  │ Manager │ │  Manager   │  │
                        │  └─────────┘ └────────────┘  │
                        └──────┬───────────┬───────────┘
                               │           │
         ┌──────────┬──────────┼───────────┼──────────┬──────────┐
         │          │          │           │          │          │
    ┌────▼────┐ ┌───▼───┐ ┌───▼────┐ ┌────▼────┐ ┌──▼───┐ ┌───▼───────┐
    │EventBus │ │State  │ │ Data   │ │Stream  │ │ HAL  │ │MonitorAPI │
    │(pub/sub)│ │Store  │ │Buffer  │ │Channel │ │(硬件) │ │(REST+WS)  │
    └────┬────┘ └───┬───┘ └───┬────┘ └────┬───┘ └──┬───┘ └───────────┘
         │          │         │            │        │
    ┌────▼──────────▼─────────▼────────────▼────────▼────────────────┐
    │                       SubModules (子模块)                       │
    │                                                                │
    │  logger │ controller │ voice_recognition │ wakeup_word │ tts   │
    │  llm_service │ llm_agent │ interaction_manager │ yolo_detector │
    │  object_tracking │ line_following │ hand_gesture │ person_follower│
    │  lidar_controller │ slam │ navigation │ perception_fusion      │
    │  calibration │ teleop                                          │
    └────────────────────────────────────────────────────────────────┘
```

### 2.3 数据流向

```
    硬件设备                StreamChannel              子模块
  ┌──────────┐          ┌───────────────┐
  │ Camera   │──帧数据──▶│ video_stream  │──▶ yolo_detector, object_tracking, ...
  │ (V4L2)   │          │ (maxsize=2)   │
  └──────────┘          └───────────────┘
  ┌──────────┐          ┌───────────────┐
  │ Mic      │──音频块──▶│ audio_input   │──▶ wakeup_word, voice_recognition
  │ (ALSA)   │          │ (maxsize=10)  │
  └──────────┘          └───────────────┘
  ┌──────────┐          ┌───────────────┐
  │ LiDAR    │──扫描数据─▶│ lidar_stream  │──▶ lidar_controller, slam
  │ (串口)   │          │ (maxsize=5)   │
  └──────────┘          └───────────────┘

    子模块                  EventBus                   子模块
  ┌──────────┐          ┌───────────────┐
  │ llm_agent│──动作事件──▶│  EventBus    │──▶ controller (执行运动)
  │          │          │  (pub/sub)    │──▶ object_tracking (开始追踪)
  └──────────┘          └───────────────┘
```

---

## 3. 启动流程

```
main.py
  ├─ 设置工作目录为 src/
  ├─ 注册信号处理（SIGTERM/SIGINT → 优雅关闭）
  └─ MainController()
       │
       ├─ 1. _init_core_infrastructure()
       │     ├─ 创建 EventBus（单例）
       │     ├─ 创建 StateStore（单例）
       │     ├─ 创建 DataBuffer（单例）
       │     └─ 初始化 ConfigManager
       │
       ├─ 2. _init_logging()
       │     └─ 初始化 Logger 子模块（最先加载）
       │
       ├─ 3. _load_platform_config()
       │     ├─ 读取环境变量 AC_FS32_PLATFORM（优先）
       │     └─ 或读取 config/system.json → platform.type
       │         0 = 测试平台, 1 = 小车, 2 = 小狗
       │
       ├─ 4. _init_private_states()
       │     └─ 设置错误追踪、重启计数、运行时间等私有状态
       │
       ├─ 5. _subscribe_events()
       │     └─ 订阅错误事件、重启请求事件
       │
       ├─ 6. _run_initializers()
       │     └─ 运行 core/init/ 注册表（模型注册等）
       │
       ├─ 7. _init_channels()
       │     ├─ video_stream  (maxsize=2)
       │     ├─ audio_input   (maxsize=10)
       │     ├─ audio_output  (maxsize=10)
       │     └─ lidar_stream  (maxsize=5)
       │
       ├─ 8. _init_hal_vars() → setup_hardware()
       │     ├─ Camera（V4L2 / DirectShow）
       │     ├─ Microphone（ALSA / PyAudio）
       │     ├─ Speaker（ALSA / PyAudio）
       │     ├─ MotorDriver（STM32 串口 /dev/rrc）
       │     └─ LiDAR（/dev/ldlidar）
       │
       ├─ 9. initialize_submodules()
       │     ├─ 读取 config/submodules.json
       │     ├─ 按 enabled_modules 顺序动态导入
       │     └─ 对每个模块：实例化 → initialize() → (auto_start → start())
       │
       ├─ 10. _init_monitor_server()
       │      └─ 如 system.json monitor.enabled=true → 启动 FastAPI 服务
       │
       ├─ 11. start()
       │      └─ 发布 SystemStartedEvent
       │
       └─ 12. run()
              └─ 进入主事件循环
```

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

```
  MainController                        SubModule
       │                                    │
       ├─ 动态导入模块 ──────────────────────▶│
       ├─ __init__(eventBus, stateStore, ..)─▶│ 构造
       ├─ initialize() ─────────────────────▶│ 加载配置、订阅事件
       ├─ start()（如 auto_start=true）─────▶│ 开始工作
       │                                    │
       │  ← 运行中：处理事件、发布事件 →      │
       │                                    │
       ├─ shutdown() ───────────────────────▶│ 取消订阅、释放资源
       └─ 删除引用                           │
```

### 4.3 错误处理

```python
# 非致命错误：记录日志，模块自行恢复
self.handle_error(e, fatal=False)

# 致命错误：发布 FatalSubsystemErrorEvent → MainController 决策（重启/降级）
self.handle_error(e, fatal=True)
```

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

### 5.5 典型事件流

```
用户说 "前进"
    │
    ▼
wakeup_word ──WakeupEvent──▶ interaction_manager
    │                              │
    │                      启动 voice_recognition
    │                              │
    ▼                              ▼
voice_recognition ──RecognitionCompletedEvent──▶ interaction_manager
    │                                                    │
    │                                            发送到 llm_agent
    │                                                    │
    ▼                                                    ▼
llm_agent ──解析动作──▶ ActionDispatcher
    │                        │
    │               ChassisMoveEvent
    │                        │
    ▼                        ▼
controller ──────────▶ MotorDriver (HAL)
    │
    ▼
电机执行前进
```

---

## 6. 硬件抽象层 (HAL)

### 6.1 抽象基类层次

```
HALDevice (基类)
  ├─ VideoDevice          # 摄像头
  ├─ AudioInputDevice     # 麦克风
  ├─ AudioOutputDevice    # 扬声器
  ├─ MotorDriverBase      # 电机/舵机控制器
  └─ LidarDevice          # LiDAR 激光雷达
```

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

---

## 7. LLM 架构

### 7.1 整体结构

```
                    ┌──────────────────────┐
                    │  interaction_manager │  编排语音交互流水线
                    │  (交互管理器)         │
                    └──────────┬───────────┘
                               │ AgentRequestEvent
                               ▼
                    ┌──────────────────────┐
                    │      llm_agent       │  对话管理 + 动作分发
                    │  (LLM Agent)         │
                    │                      │
                    │  ┌────────────────┐  │
                    │  │ActionDispatcher│  │  解析 LLM 输出 → 事件
                    │  │ActionRegistry  │  │  配置驱动的动作注册
                    │  └────────────────┘  │
                    └──────────┬───────────┘
                               │ chat()
                               ▼
                    ┌──────────────────────┐
                    │     llm_service      │  Provider 生命周期管理
                    │  (LLM 服务)          │
                    │                      │
                    │  ┌────────────────┐  │
                    │  │ PromptManager  │  │  提示词模板加载
                    │  │ KnowledgeBase  │  │  RAG 知识检索
                    │  └────────────────┘  │
                    │                      │
                    │  providers/           │
                    │  ├─ AliyunProvider   │
                    │  ├─ OpenAIProvider   │
                    │  └─ OllamaProvider  │
                    └──────────────────────┘
```

### 7.2 ActionRegistry

动作注册表通过 `config/llm_agent.json` 的 `action_registry` 字段配置驱动：

```
LLM 输出 → ActionDispatcher 解析 → ActionRegistry 查找 → 动态导入事件类 → EventBus 发布
```

支持的动作格式：
- 函数调用：`object_tracking('red')`
- 简单关键字：`stop`、`forward`、`backward`
- RGB 控制：`(255, 0, 0)`

---

## 8. 监控服务

MonitorAPI 基于 **FastAPI + Uvicorn** 提供 Web 监控界面。

| 特性 | 说明 |
|------|------|
| REST API | 查询系统状态、子模块信息 |
| WebSocket | 实时双向通信，推送事件流 |
| 静态前端 | `src/web/` 纯 HTML/JS/CSS |
| 事件缓冲 | 最多保留 200 条历史事件 |
| 端口 | 默认 9090，可配置 |

访问地址：`http://<host>:9090`
