# AC_FS32 AI 编程规范入口

> **面向 AI 自动编程助手的项目全貌与编码规范**
> 本文件是 AI 理解和操作 AC_FS32 项目的唯一入口。所有规范、约定、架构信息集中于此。

---

## §1 项目架构全貌

### 1.1 系统概述

AC_FS32 是一个**事件驱动、模块化**的智能机器人控制系统，运行在树莓派/Linux 或 Windows 开发机上。
核心设计原则：**松耦合、可热重载、硬件抽象、发布-订阅**。

### 1.2 目录结构与职责

```
AC_FS32/
├── src/                         # 源代码根目录
│   ├── main.py                  # 入口：实例化 MainController 并启动
│   ├── config.py                # 路径常量：PROJECT_ROOT, CONFIG_PATH, MODEL_PATH
│   ├── core/                    # 核心框架（不放业务逻辑）
│   │   ├── EventBus.py          # 事件总线（发布-订阅）
│   │   ├── StateStore.py        # 状态存储（轻量键值）
│   │   ├── DataBuffer.py        # 数据缓冲（重型数据，需显式释放）
│   │   ├── StreamChannel.py     # 流通道（实时流，满则丢弃最旧）
│   │   ├── MainController.py    # 主控：生命周期管理、硬件初始化、子模块编排
│   │   ├── ConfigManager.py     # 配置管理：JSON 加载/缓存/版本迁移
│   │   ├── ModelManager.py      # 模型管理：注册/查询/路径解析
│   │   ├── MonitorAPI.py        # 监控服务：FastAPI + WebSocket 双向通信
│   │   ├── pub/                 # 公共定义（所有子模块可引用）
│   │   │   ├── event/           # 公共事件类
│   │   │   │   ├── lifecycle.py # 系统生命周期事件
│   │   │   │   ├── hardware.py  # 硬件控制事件
│   │   │   │   └── errors.py    # 错误事件
│   │   │   └── states/          # 公共状态键
│   │   │       ├── system.py    # 系统状态键
│   │   │       ├── hal.py       # 硬件状态键
│   │   │       └── model.py     # 模型状态键
│   │   ├── private/             # 主控私有定义（子模块不应引用）
│   │   ├── hal/                 # 硬件抽象层
│   │   │   ├── base.py          # 抽象基类：VideoDevice, AudioInputDevice, AudioOutputDevice, MotorDriverBase
│   │   │   ├── motor_driver.py  # STM32 电机驱动（串口协议）
│   │   │   ├── hal_win/         # Windows 平台实现
│   │   │   └── hal_linux/       # Linux/ARM 平台实现
│   │   └── init/                # 初始化系统
│   │       ├── __init__.py      # 初始化器注册表（仅限核心启动钩子，不放子模块）
│   │       └── submod.py        # SubModule 抽象基类
│   ├── sub/                     # 子模块目录（所有业务模块在此）
│   │   ├── logger/              # 日志子模块（最先初始化）
│   │   ├── controller/          # 底盘控制子模块
│   │   │   ├── __init__.py      # ChassisController 主类
│   │   │   ├── events.py        # 底盘相关事件
│   │   │   └── states.py        # 底盘相关状态键
│   │   ├── voice_recognition/   # 语音识别
│   │   ├── wakeup_word/         # 唤醒词检测
│   │   ├── text_to_speech/      # 语音合成
│   │   ├── perception_fusion/   # 感知融合
│   │   └── test/                # 测试/验证脚本（模拟 MainController 调用子模块）
│   ├── model/                   # AI 模型文件
│   └── web/                     # 监控前端（纯静态 HTML/JS/CSS）
├── config/                      # 运行时配置（JSON 格式）
│   ├── submodules.json          # 子模块注册与启用配置
│   ├── system.json              # 系统级配置（平台类型、监控服务开关等）
│   ├── chassis.json             # 底盘参数
│   ├── hal.json                 # HAL 设备配置
│   └── *.json                   # 各模块独立配置文件
├── doc/                         # 文档
│   ├── SubmoduleDevelopment.md  # 子模块开发完整手册
│   └── GitWorkflow.md           # Git Flow 与提交规范
├── CONTRIBUTING.md              # 贡献指南
├── CHANGELOG                    # 版本变更日志
├── README.md                    # 项目说明
└── LICENSE                      # MPL-2.0 许可证
```

### 1.3 启动流程

```
main.py
  └─ MainController()
       ├─ 1. 初始化核心组件：EventBus, StateStore, DataBuffer, StreamChannel
       ├─ 2. 初始化 Logger 子模块（最先）
       ├─ 3. 初始化 ConfigManager, ModelManager
       ├─ 3.5 加载平台类型（从 system.json 读取 platform.type：0=测试, 1=小车, 2=小狗）
       ├─ 4. 运行初始化器注册表（core/init/*.py，按 order 排序）
       ├─ 5. 设置硬件 HAL：camera, microphone, speaker, motor_driver
       ├─ 6. 加载子模块（读 config/submodules.json → 动态导入 → 初始化）
       ├─ 7. 启动监控服务（如 config/system.json 中 monitor.enabled=true）
       ├─ 8. 发布 SystemStartedEvent
       └─ 9. 进入事件循环
```

### 1.4 系统架构图

```
                    ┌──────────────────────────┐
                    │      MainController      │
                    │  (生命周期 & 编排中心)     │
                    └────────────┬─────────────┘
                                 │
          ┌──────────┬───────────┼───────────┬──────────┐
          │          │           │           │          │
     ┌────▼────┐ ┌───▼───┐ ┌────▼────┐ ┌────▼────┐ ┌──▼───┐
     │EventBus │ │State  │ │Data    │ │Stream  │ │HAL   │
     │(pub/sub)│ │Store  │ │Buffer  │ │Channel │ │(硬件) │
     └────┬────┘ └───┬───┘ └────┬────┘ └────┬────┘ └──┬───┘
          │          │           │           │          │
     ┌────▼──────────▼───────────▼───────────▼──────────▼────┐
     │                    SubModules                          │
     │  logger │ controller │ voice_recognition │ tts │ ...  │
     └────────────────────────────────────────────────────────┘
```

---

## §2 核心组件 API 速查

### 2.1 EventBus — 事件总线

```python
from core.EventBus import Event, EventBus

# 所有事件必须继承 Event（dataclass）
@dataclass
class MyEvent(Event):
    value: int = 0

# 订阅
event_bus.subscribe(MyEvent, handler_func)    # handler_func(event: MyEvent) -> None

# 发布（同步调用所有订阅者）
event_bus.publish(MyEvent(value=42))

# 取消订阅
event_bus.unsubscribe(MyEvent, handler_func)
```

**要点**：Event 基类自动提供 `source`(str)、`event_id`(UUID)、`timestamp`(float) 字段。支持事件继承：订阅父类会收到子类事件。

### 2.2 StateStore — 状态存储

```python
state_store.set("module.feature.property", value)
state_store.get("module.feature.property", default=None)
state_store.keys()  # 返回所有键
```

**要点**：仅存放**小型、稳定的快照数据**，如布尔标志、数值、字符串。**绝对禁止**存放视频帧、音频数据等大型对象。

### 2.3 DataBuffer — 数据缓冲

```python
# 存入（带元数据）
data_buffer.put(data_id, payload, metadata={"source": "module_name", "format": "jpg"})

# 取出
payload = data_buffer.get(data_id)
metadata = data_buffer.get_metadata(data_id)

# 使用完毕必须释放
data_buffer.release(data_id)

# 检查
data_buffer.exists(data_id)
data_buffer.list_ids()
```

**要点**：用于模块间传递**重型数据**（图片、音频段等）。**必须显式调用 `release()` 释放**，否则内存泄漏。

### 2.4 StreamChannel — 流通道

```python
channel.subscribe(callback)     # callback(data) -> None
channel.unsubscribe(callback)
channel.put(data)               # 满则丢弃最旧帧
```

**要点**：用于实时数据流（模块间通信）。**子模块不应直接使用 StreamChannel 操作硬件流**——应通过 `self.get_hal_device()` 获取 HAL 设备并订阅其回调。

### 2.5 ConfigManager — 配置管理

```python
config_mgr = self.get_config_manager()             # 在 SubModule 中获取
config = config_mgr.load("chassis")                # 加载 config/chassis.json（带缓存）
config_mgr.register_migration("chassis", "1.0", "1.1", migrate_func)  # 版本迁移
```

**要点**：JSON 格式，支持 `config_version` 字段进行版本迁移。配置文件放在 `config/` 目录。

### 2.6 ModelManager — 模型管理

```python
model_mgr = self.get_model_manager()               # 在 SubModule 中获取
model_mgr.register_loader("whisper", loader_func, default_size="base")
model_path = model_mgr.get_model_path("whisper")   # 解析路径
```

---

## §3 编码规范

### 3.1 文件与目录命名

| 类型 | 规范 | 示例 |
|------|------|------|
| 模块目录 | `snake_case` | `voice_recognition/` |
| Python 文件 | `snake_case.py` | `motor_driver.py` |
| 主类名 | `CamelCase` | `VoiceRecognition` |
| 配置文件 | `snake_case.json` | `voice_recognition.json` |
| 事件类 | `CamelCase` + `Event` 后缀 | `ChassisMoveEvent` |
| 状态键 | `module.feature.property` | `chassis.current_linear_speed` |

### 3.2 代码注释风格

```python
'''
:brief 函数功能简述（必填）
:desc 详细说明（可选，复杂逻辑时填写）
:param 参数名: 参数说明
:return 返回值说明
:raises 异常类型: 异常说明
:attention 注意事项（可选）
'''
```

**原则**：注释简洁，不写显而易见的内容。模块文件头部注释包含 `:brief`、`:author`、`:date`、`:version`、`:history`。

### 3.3 文件头部模板

```python
'''
:brief 模块功能简述
:desc 详细说明（可选）

:author 你的名字
:date YYYY/MM/DD
:version X.Y.Z
:history
    X.Y.Z - YYYY/MM/DD
        :brief 变更说明
'''
```

### 3.4 错误处理

```python
# ✅ 正确：发布错误事件，不跨模块 raise
try:
    result = risky_operation()
except SpecificError as e:
    self.handle_error(e, fatal=False)    # 非致命：记录日志
except Exception as e:
    self.handle_error(e, fatal=True)     # 致命：触发 FatalSubsystemErrorEvent → 主控重启模块
```

### 3.5 日志使用

```python
from sub.logger import Logger
logger = Logger.get_logger("ModuleName")

logger.debug("[Category] 调试细节")
logger.info("[Category] 常规信息")
logger.warning("[Category] 警告")
logger.error("[Category] 错误")
```

**要点**：使用 `[Category]` 前缀标记日志类别，如 `[Audio]`、`[Motor]`、`[Event]`。

---

## §4 事件与状态定义规范

### 4.1 事件定义

```python
# src/sub/your_module/events.py
from dataclasses import dataclass
from typing import Optional
from core.EventBus import Event

@dataclass
class YourModuleActionEvent(Event):
    """事件说明"""
    param1: float = 0.0         # 参数说明
    param2: str = ""            # 参数说明
```

**规则**：
- 事件类放在各模块的 `events.py` 中
- 公共事件放在 `core/pub/event/` 中
- 所有字段必须有默认值（dataclass 要求）
- 事件名以 `Event` 结尾

### 4.2 状态键定义

```python
# src/sub/your_module/states.py

'''
状态说明
:type float
:values 浮点数，单位：m/s
'''
KEY_YOUR_MODULE_VALUE = "your_module.feature.value"
```

**规则**：
- 状态键放在各模块的 `states.py` 中
- 公共状态键放在 `core/pub/states/` 中
- 命名格式：`module.feature.property`（点分隔，snake_case）
- 每个键上方写文档注释标明 `:type` 和 `:values`

---

## §5 HAL 硬件接口

### 5.1 获取设备

```python
# 在 SubModule 中
motor = self.get_hal_device("motor")       # MotorDriver
camera = self.get_hal_device("camera")     # VideoDevice
mic = self.get_hal_device("microphone")    # AudioInputDevice
speaker = self.get_hal_device("speaker")   # AudioOutputDevice
```

### 5.2 MotorDriver API（STM32 串口协议）

**电机控制**：
```python
motor.set_motor_speed([[motor_id, speed], ...])   # motor_id: 1-4, speed: -1.0~1.0
motor.set_motor_duty([[motor_id, duty], ...])
```

**PWM 舵机**（板载 1-4 路）：
```python
motor.pwm_servo_set_position(duration_ms, [[servo_id, position], ...])  # position: 500-2500μs
motor.pwm_servo_read_position(servo_id)   # → int
motor.pwm_servo_set_offset([[servo_id, offset], ...])
```

**总线舵机**：
```python
motor.bus_servo_set_position(duration_ms, [[servo_id, position], ...])  # position: 0-1000
motor.bus_servo_stop([servo_id, ...])
motor.bus_servo_enable_torque(servo_id, enable)
motor.bus_servo_set_id(current_id, new_id)
motor.bus_servo_read_position(servo_id)   # → int
motor.bus_servo_read_vin(servo_id)        # → int (mV)
motor.bus_servo_read_temp(servo_id)       # → int (°C)
```

**传感器**（需先调用 `motor.enable_reception(True)`）：
```python
motor.get_imu()       # → (ax, ay, az, gx, gy, gz) 或 None
motor.get_battery()   # → int (mV) 或 None
motor.get_button()    # → (key_id, state) 或 None
motor.get_gamepad()   # → (axes, buttons) 或 None
motor.get_sbus()      # → [16 channel values] 或 None
```

**外设控制**：
```python
motor.set_buzzer(freq_hz, duration_s)                    # → bool
motor.set_led(on)                                        # → bool
motor.set_led_blink(on_time, off_time, repeat, led_id)   # → bool
motor.set_rgb([(index, r, g, b), ...])                   # → bool
motor.set_oled_text(line, text)                           # → bool
```

**串口协议格式**：`0xAA 0x55 Length FuncID Data CRC8`，波特率 1000000。

### 5.3 平台检测

HAL 自动检测运行平台：
- **Linux/ARM**：使用 `/dev/rrc` 串口、V4L2 摄像头、ALSA 音频
- **Windows**：使用 COM 端口（开发/模拟用）、DirectShow 摄像头、PyAudio

### 5.4 平台类型配置

通过 `config/system.json` 的 `platform.type` 字段区分业务平台：

| 值 | 常量 | 说明 |
|----|------|------|
| 0 | `PLATFORM_TEST` | 测试平台 (Windows)，跳过电机初始化 |
| 1 | `PLATFORM_CAR` | 小车 (Ackermann 底盘) |
| 2 | `PLATFORM_DOG` | 小狗 (四足机器人) |

```python
# 子模块中获取平台类型
from core.pub.states.system import PLATFORM_CAR, PLATFORM_DOG
platform = self.get_platform()   # 返回 0/1/2
```

---

## §6 Git 工作流

### 6.1 分支模型 — Git Flow

| 分支 | 说明 | 创建自 | 合并到 |
|------|------|--------|--------|
| `main` | 生产分支，始终可部署 | — | — |
| `develop` | 开发主干，集成最新特性 | `main` | `main`(via release) |
| `feature/*` | 功能开发 | `develop` | `develop` |
| `release/*` | 发布准备 | `develop` | `main` + `develop` |
| `hotfix/*` | 紧急修复 | `main` | `main` + `develop` |

### 6.2 分支命名

```
feature/controller-motion       # 功能分支
feature/monitor-fastapi          # 功能分支
hotfix/websocket-crash           # 热修复
release/0.5.0                    # 发布分支
```

### 6.3 Conventional Commits

```
<type>(<scope>): <subject>

[optional body]

[optional footer]
```

**Type**：

| Type | 说明 | 示例 |
|------|------|------|
| `feat` | 新功能 | `feat(controller): 添加定时运动支持` |
| `fix` | Bug 修复 | `fix(hal): 修复串口超时处理` |
| `docs` | 文档 | `docs(readme): 更新项目结构` |
| `refactor` | 重构 | `refactor(event): 优化事件分发性能` |
| `perf` | 性能优化 | `perf(stream): 减少帧拷贝` |
| `test` | 测试 | `test(controller): 添加外设验证脚本` |
| `chore` | 构建/工具 | `chore(deps): 更新 fastapi 版本` |
| `style` | 格式调整 | `style(core): 统一注释风格` |

**Scope 列表**：`core`, `controller`, `hal`, `monitor`, `tts`, `asr`, `wakeup`, `perception`, `config`, `doc`, `deps`

### 6.4 版本号 — SemVer

`MAJOR.MINOR.PATCH`
- **MAJOR**：不兼容的 API 变更
- **MINOR**：向后兼容的功能新增
- **PATCH**：向后兼容的 Bug 修复

---

## §7 新模块开发 Checklist

创建一个新的子模块需要完成以下步骤：

- [ ] 1. **创建目录** `src/sub/module_name/`
- [ ] 2. **实现主类** `__init__.py` — 继承 `SubModule`，实现 `initialize()`、`shutdown()`、`restart()`
- [ ] 3. **定义事件** `events.py`（可选）— `@dataclass` 继承 `Event`
- [ ] 4. **定义状态键** `states.py`（可选）— `KEY_MODULE_FEATURE = "module.feature"`
- [ ] 5. **创建配置** `config/module_name.json`（可选）— 含 `_meta.version`
- [ ] 6. **注册模块** `config/submodules.json` — 添加模块条目
- [ ] 7. **编写测试** `src/sub/test/test_module_name.py` — 用 TestMainController 模式
- [ ] 8. **更新文档** `CHANGELOG` — 在最新版本条目中记录

### 模块注册格式

```json
// config/submodules.json
{
  "enabled_modules": ["logger", "your_module"],
  "modules": {
    "your_module": {
      "enabled": true,
      "auto_start": false,
      "class_name": "YourModule",
      "config_file": "your_module.json"
    }
  }
}
```

### SubModule 模板

```python
from core.init.submod import SubModule

class YourModule(SubModule):
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "YourModule"

    def initialize(self, **kwargs) -> None:
        # 1. 加载配置
        # 2. 获取 HAL 设备（如需）
        # 3. 初始化状态
        # 4. 订阅事件
        self._initialized = True

    def shutdown(self) -> None:
        # 1. 取消订阅
        # 2. 释放资源
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)
```

---

## §8 配置文件格式约定

### 8.1 标准格式

```json
{
  "_meta": {
    "version": "1.0.0",
    "module": "module_name"
  },
  "enabled": true,
  "auto_start": false,
  "feature_group": {
    "param1": "value1",
    "param2": 42
  }
}
```

### 8.2 规则

- 格式：JSON，UTF-8 编码
- 文件名：与模块目录名一致（`snake_case.json`）
- 放置位置：`config/` 目录
- 版本字段：`_meta.version`，用于 ConfigManager 迁移
- 注释：使用 `"_comment"` 键（JSON 不支持注释）
- 嵌套：使用逻辑分组（如 `geometry`、`limits`、`motor`、`servo`）

### 8.3 版本迁移

```python
def migrate_v1_to_v2(config):
    config["new_field"] = "default_value"
    return config

config_mgr.register_migration("module_name", "1.0.0", "2.0.0", migrate_v1_to_v2)
```

---

## §9 测试规范

### 9.1 测试脚本位置

所有测试/验证脚本放在 `src/sub/test/` 目录。

### 9.2 TestMainController 模式

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from core.StreamChannel import StreamChannel

class TestMainController:
    def __init__(self):
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        self.stream_channel = StreamChannel(name="test")
        
    def initialize_module(self):
        from sub.your_module import YourModule
        self.module = YourModule(
            self.event_bus, self.state_store,
            self.data_buffer, self.stream_channel
        )
        self.module.initialize()
```

### 9.3 验证要点

- 每个测试函数独立、有清晰的标题日志
- 使用 `assert` 验证状态变化
- 硬件测试脚本每步之间留足观察间隔（5 秒）
- 支持 Ctrl+C 安全中断

---

## §10 禁止事项 / 反模式清单

以下是**绝对不允许**的做法：

1. **❌ 不要在 EventBus handler 中阻塞** — handler 必须快速返回，耗时操作放入线程
2. **❌ 不要把帧/音频放入 StateStore** — StateStore 仅存小型快照数据
3. **❌ 不要直接操作串口** — 必须通过 HAL MotorDriver
4. **❌ 不要忘记 `DataBuffer.release()`** — 必须显式释放，否则内存泄漏
5. **❌ 不要跨模块边界 `raise` 异常** — 应使用 `self.handle_error()` 发布错误事件
6. **❌ 不要用 StreamChannel 操作硬件流** — 应通过 `self.get_hal_device()` 获取 HAL 设备
7. **❌ 不要把子模块注册到 `core/init/`** — 子模块通过 `config/submodules.json` 管理
8. **❌ 不要硬编码硬件端口/参数** — 通过 `config/*.json` 配置
9. **❌ 不要在子模块中直接 `import core.MainController`** — 用 `self._main_controller` 引用
10. **❌ 不要修改 `core/` 下的代码来适配业务逻辑** — 业务逻辑放在 `sub/` 中

---

## §11 快速参考

### 常用事件

| 事件 | 来源 | 用途 |
|------|------|------|
| `SystemStartingEvent` | MainController | 系统启动中 |
| `SystemStartedEvent` | MainController | 系统已启动 |
| `SystemShutdownRequestEvent` | 任意模块 | 请求关闭系统 |
| `SubsystemErrorEvent` | 子模块 | 非致命错误报告 |
| `FatalSubsystemErrorEvent` | 子模块 | 致命错误（触发重启） |
| `SubmoduleReloadRequestEvent` | 任意模块 | 请求热重载子模块 |
| `VideoStreamControlEvent` | 任意模块 | 启停视频流 |
| `AudioInputStreamControlEvent` | 任意模块 | 启停音频输入流 |
| `ChassisMoveEvent` | 任意模块 | 底盘移动控制 |
| `ChassisStopEvent` | 任意模块 | 底盘停止 |

### 常用状态键

| 键 | 类型 | 说明 |
|----|------|------|
| `system.platform` | int | 平台类型 (0=测试, 1=小车, 2=小狗) |
| `system.initialized` | bool | 系统是否已初始化 |
| `system.running` | bool | 系统是否运行中 |
| `hal.motor_driver.available` | bool | MotorDriver 是否可用 |
| `chassis.state` | str | 底盘状态 (IDLE/MOVING/TURNING/...) |
| `chassis.current_linear_speed` | float | 当前线速度 (m/s) |

### 关键文档

| 文档 | 路径 | 面向 |
|------|------|------|
| 子模块开发手册 | `doc/SubmoduleDevelopment.md` | 子模块开发者 |
| Git 工作流 | `doc/GitWorkflow.md` | 所有开发者 |
| 贡献指南 | `CONTRIBUTING.md` | 新贡献者 |
| 变更日志 | `CHANGELOG` | 版本追踪 |

如果上述内容有任何不清楚或缺失的地方，请告诉我需要补充什么。
