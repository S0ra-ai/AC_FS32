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
                    │  └─ OpenAIProvider   │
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

---

## 9. 语音交互与人员跟随

### 9.1 语音交互概述

AC_FS32 以**语音作为唯一的用户交互方式**。整个语音交互流水线由 InteractionManager 编排：

```
唤醒词检测 → 语音识别(ASR) → LLM 理解 → 动作执行 → 语音合成(TTS) 反馈
```

在此基础上，系统提供了**通用语音确认机制**（VoiceConfirmation），使任意子模块能在关键决策点请求用户确认，无需每个模块自行实现 TTS+ASR 流程。

### 9.2 通用语音确认机制

#### 架构

```
请求方模块 → VoiceConfirmRequestEvent(prompt, confirmation_id, timeout)
                    ↓
         InteractionManager（进入 CONFIRMING 状态）
                    ↓
         TTS 播报 prompt → ASR 监听用户回答 → 关键词匹配
                    ↓
         VoiceConfirmResponseEvent(confirmation_id, confirmed, timed_out)
                    ↓
请求方模块 ← 根据 confirmation_id 匹配并处理结果
```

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

#### 时序图

<p align="center">
  <img src="diagrams/voice_confirm_sequence.svg" alt="语音确认时序" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/voice_confirm_sequence.drawio)

### 9.3 人员跟随状态机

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

```
             FollowStartEvent                  检测到人                确认跟随
  IDLE ──────────────────────▶ SEARCHING ──────────────▶ CONFIRMING ────────────▶ FOLLOWING
                                   ▲                       │                       │
                                   │                       │ 拒绝/超时              │ 目标丢失
                                   │                       ▼                       ▼
                                   │                     IDLE                     LOST
                                   │                                               │
                                   │    确认继续搜索                    丢失超时      │ 重新捕获
                                   ◄────────────────── CONFIRMING_LOST ◄───────────┤
                                                           │                       │
                                                           │ 拒绝/超时              ▼
                                                           ▼                   FOLLOWING
                                                         IDLE              (TTS: "重新找到目标")
```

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

### 9.4 InteractionManager 状态扩展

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

## §10 四足平台（小狗）

### 10.1 架构总览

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

### 10.2 硬件映射

| 组件 | 数量 | ID 范围 | 说明 |
|------|------|---------|------|
| 腿部舵机 | 8 | 1-8 | 4 腿 × 2 关节（髋关节 + 膝关节） |
| 机械臂舵机 | 3 | 9-11 | 舵机 9 底座 + 10/11 夹爪 |
| IMU | 1 | — | MPU6050 六轴（加速度 + 陀螺仪） |

### 10.3 运动学策略

`QuadrupedKinematics` 继承 `KinematicsBase`，但与阿克曼策略不同：

- **compute()**: 委托 `PuppyMotionEngine.move(x, y, yaw_rate)`，引擎内部直接驱动舵机，返回空的 `KinematicsResult`
- **compute_odometry()**: 返回零值（无编码器，后续可融合 IMU）
- **init_engine()**: ChassisController 初始化时注入 `motor_driver`，创建引擎实例

### 10.4 PuppyMotionEngine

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

### 10.5 动作组系统

`ActionGroupPlayer` 从 SQLite 数据库文件（`.d6ac` / `.d6a`）中回放预录动作序列。

**帧格式**：
- **舵机脉冲模式**（`act[2]` 为 int）：直接设置各舵机脉冲宽度
- **足端 IK 模式**（`act[2]` 为 float）：12 个浮点数 → 4 足 × 3 坐标，通过逆运动学解算

**特性**：
- 后台线程异步播放
- 支持中途取消
- 播放完成发布 `PuppyActionCompleteEvent`
- 30+ 预录动作（sit, wave, bow, push_up, twist 等）

### 10.6 四足专有事件

| 事件 | 说明 |
|------|------|
| `PuppyStanceEvent` | 姿态控制（高度、俯仰、横滚） |
| `PuppyGaitEvent` | 步态切换 |
| `PuppyActionEvent` | 动作组执行 |
| `PuppyActionCompleteEvent` | 动作完成通知 |
| `PuppyGoHomeEvent` | 回归站姿 |
| `PuppyArmEvent` | 机械臂控制 |
| `PuppySelfBalanceEvent` | IMU 自平衡开关 |

### 10.7 配置文件

四足平台使用 `config/controller_quadruped.json`，包含：
- `gaits`: 8 种步态参数（overlap_time, swing_time, clearance_time, z_clearance）
- `stances`: 7 种预设姿态（stand, lie_down, look_down, stand_low 等）
- `legs.servo_map`: 4 腿 × 2 舵机 ID 映射
- `arm`: 机械臂配置（舵机 9-11）
- `self_balancing`: IMU 自平衡参数（update_rate, filter_k2）
- `action_groups_dir`: 动作组文件目录路径

### 10.8 LLM 语音指令

通过 `config/llm_agent.json` 注册四足专属动作：

| 语音指令 | 动作 | 事件 |
|----------|------|------|
| "坐下" | 坐下 | `PuppyActionEvent("sit")` |
| "站起来" | 站立 | `PuppyGoHomeEvent` |
| "招手" | 招手 | `PuppyActionEvent("wave")` |
| "鞠躬" | 鞠躬 | `PuppyActionEvent("bow")` |
| "俯卧撑" | 俯卧撑 | `PuppyActionEvent("push_up")` |
| "快走/慢走" | 步态 | `PuppyGaitEvent(gait_name)` |
