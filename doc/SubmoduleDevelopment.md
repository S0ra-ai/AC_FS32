# 子模块开发者规范

> **AC_FS32 智能机器人控制系统** - 子模块开发完整指南

本文档面向子模块开发者，提供核心架构、开发规范、API 使用和最佳实践。

## 📑 目录

1. [项目结构](#项目结构)
2. [快速开始](#快速开始)
3. [核心架构](#核心架构)
4. [事件系统](#事件系统)
5. [状态管理](#状态管理)
6. [数据流通道](#数据流通道)
7. [日志系统](#日志系统)
8. [开发规范](#开发规范)
9. [完整示例](#完整示例)
10. [常见问题](#常见问题)

---

## 项目结构

```
AC_FS32/
├── src/
│   ├── main.py                 # 程序入口
│   ├── core/                   # 核心模块
│   │   ├── EventBus.py        # 事件总线
│   │   ├── StateStore.py      # 状态存储
│   │   ├── DataBuffer.py      # 数据缓冲
│   │   ├── StreamChannel.py   # 流通道
│   │   ├── MainController.py  # 主控制器
│   │   ├── ModelManager.py    # 模型管理器
│   │   ├── hal/               # 硬件抽象层
│   │   ├── init/              # 初始化系统
│   │   ├── pub/               # 公共模块（子模块可用）
│   │   │   ├── event/        # 公共事件
│   │   │   └── states/       # 公共状态键
│   │   └── private/          # 私有模块（主控专用）
│   ├── sub/                   # 子模块目录（你的代码在这里）
│   │   ├── logger/           # 日志模块
│   │   └── your_module/      # 你的子模块
│   └── model/                # AI 模型模块
│       └── model_*/         # 具体模型实现
├── config/                    # 配置文件
├── doc/                       # 文档
│   └── SubmoduleDevelopment.md  # 本文档
└── CHANGELOG                  # 变更日志
```

---

## 快速开始

### 创建子模块

1. **在 `src/sub/` 目录下创建模块包**

```
src/sub/
├── your_module/
│   ├── __init__.py      # 必须导出主类
│   ├── events.py        # 模块私有事件（可选）
│   ├── states.py        # 模块私有状态键（可选）
│   └── ...
```

2. **实现子模块类**

```python
# src/sub/your_module/__init__.py
from core import EventBus, StateStore, DataBuffer, StreamChannel
from core.pub.event import SystemStartingEvent, SystemStoppingEvent
from sub.logger import Logger


class YourModule:
    """你的子模块"""
    
    def __init__(
        self, 
        event_bus: EventBus,
        state_store: StateStore,
        data_buffer: DataBuffer,
        channels: dict[str, StreamChannel]
    ):
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.channels = channels
        
        # 初始化日志
        self.logger = Logger.get_logger("YourModule")
        
        # 订阅系统生命周期事件
        self.event_bus.subscribe(SystemStartingEvent, self._on_system_starting)
        self.event_bus.subscribe(SystemStoppingEvent, self._on_system_stopping)
        
        self.logger.info("YourModule initialized")
    
    def _on_system_starting(self, event: SystemStartingEvent):
        """系统启动中 - 准备资源"""
        self.logger.info("System is starting, preparing resources...")
        # 初始化资源
    
    def _on_system_stopping(self, event: SystemStoppingEvent):
        """系统停止中 - 清理资源"""
        self.logger.info(f"System stopping, reason: {event.reason}")
        # 根据停止原因采取不同的清理策略
        if event.reason == "normal":
            self._save_state()
        elif event.reason == "restart":
            self._keep_temp_data()
    
    def _save_state(self):
        """保存状态"""
        pass
    
    def _keep_temp_data(self):
        """保留临时数据"""
        pass
```

3. **注册为初始化器（可选）**

如果需要在系统启动时自动初始化：

```python
# src/sub/your_module/__init__.py
from core.init import register_initializer

@register_initializer(priority=100)
def initialize(event_bus, state_store, data_buffer):
    """
    初始化器函数
    
    :param event_bus: 事件总线
    :param state_store: 状态存储
    :param data_buffer: 数据缓冲
    """
    channels = {
        "video_stream": ...,
        "audio_input": ...,
        "audio_output": ...
    }
    module = YourModule(event_bus, state_store, data_buffer, channels)
    # 存储模块实例供后续使用
    data_buffer.put("your_module_instance", module)
```

---

## 核心架构

### 核心组件

AC_FS32 提供四大核心组件，所有子模块必须使用：

```python
from core import EventBus, StateStore, DataBuffer, StreamChannel
```

#### 1. EventBus - 事件总线

用于模块间异步通信，发布-订阅模式。

**基本用法**

```python
from core import EventBus
from core.pub.event import SystemStoppingEvent

# 订阅事件
event_bus.subscribe(SystemStoppingEvent, self._handle_stopping)

# 发布事件
event_bus.publish(SystemStoppingEvent(reason="normal", detail="User shutdown"))
```

**自定义事件**

```python
# your_module/events.py
from dataclasses import dataclass
from core.EventBus import Event

@dataclass
class YourModuleEvent(Event):
    """你的模块事件"""
    module_name: str = "your_module"
    message: str = ""
    data: dict = None
```

#### 2. StateStore - 状态存储

线程安全的全局状态存储，支持键值对存储和查询。

**基本用法**

```python
from core import StateStore

# 设置状态
state_store.set("your_module.status", "running")
state_store.set("your_module.counter", 0)

# 获取状态
status = state_store.get("your_module.status", default="stopped")

# 更新状态
counter = state_store.get("your_module.counter", 0)
state_store.set("your_module.counter", counter + 1)
```

**状态键命名规范**

```
<模块>.<功能>.<属性>
```

示例：
- `logger.level`: 日志级别
- `your_module.processing.enabled`: 处理开关
- `your_module.worker.count`: 工作线程数量

#### 3. DataBuffer - 数据缓冲

用于模块间共享大数据对象或临时数据。

**基本用法**

```python
from core import DataBuffer, DataStatus

# 存储数据
data_buffer.put("your_module.result", result_data)

# 获取数据
result = data_buffer.get("your_module.result")

# 检查数据状态
status = data_buffer.check("your_module.result")
# 返回 DataStatus: NOT_EXISTS, VALID, EXPIRED, ERROR

# 设置过期时间（秒）
data_buffer.put("temp_data", data, ttl=60)

# 删除数据
data_buffer.remove("your_module.result")
```

#### 4. StreamChannel - 流通道

用于实时数据流传输（如视频帧、音频数据）。

**基本用法**

```python
from core import StreamChannel

# 创建通道
channel = StreamChannel("your_stream", maxsize=10)

# 发布数据（生产者）
channel.publish(data)

# 订阅数据（消费者）
def process_data(data):
    # 处理数据
    print(f"Received: {data}")

channel.subscribe(process_data)

# 取消订阅
channel.unsubscribe(process_data)
```

**使用主控提供的通道**

```python
class YourModule:
    def __init__(self, event_bus, state_store, data_buffer, channels):
        # 使用视频流
        self.video_channel = channels.get("video_stream")
        if self.video_channel:
            self.video_channel.subscribe(self._process_video_frame)
    
    def _process_video_frame(self, frame):
        """处理视频帧"""
        # 处理逻辑
        pass
```

---

## 事件系统

### 公共事件

所有子模块可以订阅和发布的标准事件。

#### 系统生命周期事件

```python
from core.pub.event import (
    SystemStartingEvent,      # 系统启动中
    SystemStartedEvent,       # 系统已启动
    SystemStoppingEvent,      # 系统停止中
    SystemStoppedEvent,       # 系统已停止
    SystemRestartingEvent,    # 系统重启中
    SystemRestartedEvent,     # 系统已重启
    SystemShutdownRequestEvent # 关闭请求
)
```

**停止原因**

`SystemStoppingEvent` 提供 `reason` 参数，告诉子模块为什么停止：

| 原因 | 说明 | 建议操作 |
|------|------|----------|
| `"normal"` | 正常关闭 | 保存所有数据 |
| `"restart"` | 系统重启 | 保留临时数据 |
| `"fatal_error"` | 致命错误 | 紧急保存关键数据 |
| `"user_request"` | 用户请求 | 完成当前任务后退出 |
| `"exception"` | 异常 | 快速清理 |

**示例：根据原因采取不同操作**

```python
def _on_system_stopping(self, event: SystemStoppingEvent):
    if event.reason == "normal":
        # 正常关闭：完整保存
        self._save_all_data()
        self._cleanup_resources()
    elif event.reason == "restart":
        # 重启：保留内存数据
        self._save_critical_data()
    elif event.reason == "fatal_error":
        # 致命错误：快速保存
        self._emergency_save()
```

#### 硬件控制事件

```python
from core.pub.event import (
    VideoStreamControlEvent,       # 视频流控制
    AudioInputStreamControlEvent,  # 音频输入控制
    AudioOutputStreamControlEvent  # 音频输出控制
)

# 订阅视频流控制
event_bus.subscribe(VideoStreamControlEvent, self._on_video_control)

def _on_video_control(self, event: VideoStreamControlEvent):
    if event.action == "start":
        # 视频流启动
        self.logger.info(f"Video: {event.width}x{event.height} @ {event.fps}fps")
    elif event.action == "stop":
        # 视频流停止
        pass
```

#### 错误事件

```python
from core.pub.event import (
    SubsystemErrorEvent,      # 子模块错误
    FatalSubsystemErrorEvent, # 子模块致命错误
    ControllerErrorEvent,     # 主控错误
    ExternalErrorEvent        # 外部依赖错误
)

# 发布错误事件
event_bus.publish(SubsystemErrorEvent(
    module="your_module",
    level="ERROR",
    message="Processing failed",
    detail=traceback.format_exc()
))

# 发布致命错误（会触发系统重启）
event_bus.publish(FatalSubsystemErrorEvent(
    module="your_module",
    message="Critical failure",
    detail="Cannot recover"
))
```

### 请求系统关闭

```python
from core.pub.event import SystemShutdownRequestEvent

# 优雅关闭
event_bus.publish(SystemShutdownRequestEvent(
    reason="user_request",
    detail="User clicked shutdown",
    graceful=True,
    timeout=5.0
))
```

---

## 状态管理

### 公共状态键

系统提供的公共状态，所有子模块可读。

```python
from core.pub.states import (
    # 系统状态
    KEY_SYSTEM_INITIALIZED,
    KEY_SYSTEM_RUNNING,
    KEY_SYSTEM_VIDEO_ENABLED,
    KEY_SYSTEM_AUDIO_IN_ENABLED,
    KEY_SYSTEM_AUDIO_OUT_ENABLED,
    
    # 硬件状态
    KEY_HAL_CAMERA_AVAILABLE,
    KEY_HAL_MICROPHONE_AVAILABLE,
    KEY_HAL_SPEAKER_AVAILABLE,
    
    # 模型管理器状态
    KEY_MODEL_MANAGER_AVAILABLE,
    KEY_MODEL_MANAGER_INITIALIZED,
    KEY_MODEL_MANAGER_MODELS_COUNT,
)

# 使用示例
if state_store.get(KEY_SYSTEM_RUNNING):
    # 系统正在运行
    pass

if state_store.get(KEY_HAL_CAMERA_AVAILABLE):
    # 摄像头可用
    pass
```

### 定义私有状态键

为你的模块定义专用状态键：

```python
# your_module/states.py

'''
:brief 你的模块状态键定义
'''

# === 模块运行状态 ===

'''
模块是否已初始化
:type bool
'''
KEY_YOUR_MODULE_INITIALIZED = "your_module.initialized"

'''
模块当前状态
:type str
:values running, stopped, error, paused
'''
KEY_YOUR_MODULE_STATUS = "your_module.status"

'''
工作线程数量
:type int
'''
KEY_YOUR_MODULE_WORKER_COUNT = "your_module.worker.count"
```

---

## 数据流通道

### 标准通道

主控提供三个标准流通道：

| 通道名 | 用途 | 数据类型 | 队列大小 |
|--------|------|----------|----------|
| `video_stream` | 视频帧 | numpy.ndarray | 2 |
| `audio_input` | 音频输入 | bytes | 10 |
| `audio_output` | 音频输出 | bytes | 10 |

### 订阅数据流

```python
class YourModule:
    def __init__(self, event_bus, state_store, data_buffer, channels):
        # 订阅视频流
        if "video_stream" in channels:
            channels["video_stream"].subscribe(self._process_video)
        
        # 订阅音频输入
        if "audio_input" in channels:
            channels["audio_input"].subscribe(self._process_audio_input)
    
    def _process_video(self, frame):
        """处理视频帧"""
        # frame 是 numpy 数组
        height, width = frame.shape[:2]
        # 你的处理逻辑
    
    def _process_audio_input(self, audio_data):
        """处理音频数据"""
        # audio_data 是 bytes
        # 你的处理逻辑
```

### 发布数据流

```python
class YourModule:
    def __init__(self, event_bus, state_store, data_buffer, channels):
        self.audio_out_channel = channels.get("audio_output")
    
    def play_audio(self, audio_bytes):
        """播放音频"""
        if self.audio_out_channel:
            self.audio_out_channel.publish(audio_bytes)
```

---

## 日志系统

### 使用日志

```python
from sub.logger import Logger

class YourModule:
    def __init__(self, event_bus, state_store, data_buffer, channels):
        # 获取模块专用 logger
        self.logger = Logger.get_logger("YourModule")
        
        self.logger.debug("Debug message")
        self.logger.info("Info message")
        self.logger.warning("Warning message")
        self.logger.error("Error message")
        self.logger.critical("Critical message")
        
        # 异常日志
        try:
            risky_operation()
        except Exception:
            self.logger.exception("Operation failed")
```

### 日志级别

默认级别为 `INFO`，可通过主控或事件动态调整：

```python
# 方法1：通过主控
main_controller.set_log_level("DEBUG")

# 方法2：发布事件
from sub.logger.events import LogLevelChangeEvent
event_bus.publish(LogLevelChangeEvent(level="DEBUG"))
```

### 日志最佳实践

```python
# ✅ 好的做法
self.logger.info("Processing started")
self.logger.debug(f"Processing frame {frame_id} with size {size}")
self.logger.error(f"Failed to load model: {model_name}")

# ❌ 避免
print("Debug info")  # 不要使用 print
self.logger.debug("x=" + str(x))  # 使用 f-string 替代字符串拼接
```

---

## 开发规范

### 代码注释

采用项目统一的注释风格（参见 `doc/dev/CommentStyle.txt`）：

```python
'''
:brief 模块/类/函数的简要说明
:desc 详细说明（可选）
:param 参数名: 参数说明
:return 返回值说明
:raises 异常类型: 异常说明
'''
```

### Git 提交规范

遵循 Conventional Commits：

```
<type>(<scope>): <subject>

[optional body]
```

**Type 类型**

- `feat`: 新功能
- `fix`: Bug 修复
- `docs`: 文档更新
- `refactor`: 代码重构
- `perf`: 性能优化
- `test`: 测试相关
- `chore`: 构建/工具变动

**示例**

```bash
git commit -m "feat(speech): 添加语音识别功能"
git commit -m "fix(logger): 修复日志文件路径错误"
git commit -m "refactor(event): 优化事件订阅机制"
```

### 异常处理

```python
# ✅ 正确的异常处理
try:
    result = risky_operation()
except SpecificError as e:
    self.logger.error(f"Operation failed: {e}")
    # 发布错误事件
    self.event_bus.publish(SubsystemErrorEvent(
        module="your_module",
        message=str(e),
        detail=traceback.format_exc()
    ))
except Exception as e:
    self.logger.exception("Unexpected error")
    # 致命错误
    self.event_bus.publish(FatalSubsystemErrorEvent(
        module="your_module",
        message="Critical failure"
    ))
```

---

## 开发规范

### 代码注释规范

#### 模块级注释

```python
'''
:brief 模块简要说明
:desc 详细说明（可选）
:author 作者名 (可选)
:date 创建日期 (可选)
'''
```

#### 函数/方法注释

```python
'''
:brief 函数功能简述
:desc 详细说明（可选）
:param 参数名: 参数说明
:return 返回值说明
:raises 异常类型: 异常说明
'''
```

#### 类注释

```python
'''
:brief 类的简要说明
:desc 详细说明（可选）
'''
```

#### 状态键注释

```python
'''
状态键说明
:type 数据类型
:values 可能的值（可选）
'''
KEY_MODULE_STATUS = "module.status"
```

### Git 提交规范

采用 **Conventional Commits** 规范：

```
<type>(<scope>): <subject>
```

#### Type 类型

| Type | 说明 | 示例 |
|------|------|------|
| **feat** | 新功能 | `feat(logger): 添加日志轮转功能` |
| **fix** | Bug 修复 | `fix(model): 修复模型加载内存泄漏` |
| **docs** | 文档更新 | `docs(readme): 更新安装说明` |
| **refactor** | 重构 | `refactor(event): 重构事件总线实现` |
| **perf** | 性能优化 | `perf(stream): 优化音频流处理性能` |
| **test** | 测试相关 | `test(model): 添加模型加载单元测试` |

#### Scope 范围

- **core**: 核心模块
- **model**: 模型模块
- **sub**: 子模块
- **logger**: 日志模块
- **event**: 事件系统

### 异常处理

```python
# ✅ 正确的异常处理
try:
    result = risky_operation()
except SpecificError as e:
    self.logger.error(f"Operation failed: {e}")
    # 发布错误事件
    self.event_bus.publish(SubsystemErrorEvent(
        module="your_module",
        message=str(e),
        detail=traceback.format_exc()
    ))
except Exception as e:
    self.logger.exception("Unexpected error")
    # 致命错误
    self.event_bus.publish(FatalSubsystemErrorEvent(
        module="your_module",
        message="Critical failure"
    ))
```

---

## 完整示例

### 示例1：简单的数据处理模块

```python
# src/sub/data_processor/__init__.py
from core import EventBus, StateStore, DataBuffer, StreamChannel
from core.pub.event import SystemStoppingEvent
from sub.logger import Logger


class DataProcessor:
    """数据处理模块示例"""
    
    def __init__(
        self, 
        event_bus: EventBus,
        state_store: StateStore,
        data_buffer: DataBuffer,
        channels: dict[str, StreamChannel]
    ):
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.logger = Logger.get_logger("DataProcessor")
        
        # 订阅视频流
        video_channel = channels.get("video_stream")
        if video_channel:
            video_channel.subscribe(self._process_frame)
            self.logger.info("Subscribed to video stream")
        
        # 订阅停止事件
        self.event_bus.subscribe(SystemStoppingEvent, self._on_stopping)
        
        # 初始化状态
        self.state_store.set("data_processor.frames_processed", 0)
        self.logger.info("DataProcessor initialized")
    
    def _process_frame(self, frame):
        """处理视频帧"""
        try:
            # 你的处理逻辑
            processed_frame = self._do_processing(frame)
            
            # 更新计数
            count = self.state_store.get("data_processor.frames_processed", 0)
            self.state_store.set("data_processor.frames_processed", count + 1)
            
            # 存储结果
            self.data_buffer.put("data_processor.last_result", processed_frame)
            
        except Exception as e:
            self.logger.error(f"Frame processing failed: {e}")
    
    def _do_processing(self, frame):
        """实际的处理逻辑"""
        # 你的算法
        return frame
    
    def _on_stopping(self, event: SystemStoppingEvent):
        """系统停止时的清理"""
        frames_count = self.state_store.get("data_processor.frames_processed", 0)
        self.logger.info(f"Stopping. Processed {frames_count} frames. Reason: {event.reason}")


# 注册初始化器
from core.init import register_initializer

@register_initializer(priority=100)
def initialize(event_bus, state_store, data_buffer):
    """初始化数据处理模块"""
    # 假设 channels 已经在其他地方创建
    channels = data_buffer.get("system.channels", {})
    processor = DataProcessor(event_bus, state_store, data_buffer, channels)
    data_buffer.put("data_processor.instance", processor)
```

### 示例2：带工作线程的模块

```python
# src/sub/background_worker/__init__.py
import threading
import time
from core import EventBus, StateStore, DataBuffer
from core.pub.event import SystemStoppingEvent
from sub.logger import Logger


class BackgroundWorker:
    """后台工作模块示例"""
    
    def __init__(self, event_bus: EventBus, state_store: StateStore, data_buffer: DataBuffer):
        self.event_bus = event_bus
        self.state_store = state_store
        self.data_buffer = data_buffer
        self.logger = Logger.get_logger("BackgroundWorker")
        
        self.running = False
        self.worker_thread = None
        
        # 订阅停止事件
        self.event_bus.subscribe(SystemStoppingEvent, self._on_stopping)
        
        self.logger.info("BackgroundWorker initialized")
    
    def start(self):
        """启动后台工作线程"""
        if self.running:
            self.logger.warning("Worker already running")
            return
        
        self.running = True
        self.worker_thread = threading.Thread(
            target=self._worker_loop,
            name="BackgroundWorker",
            daemon=True
        )
        self.worker_thread.start()
        self.logger.info("Worker thread started")
    
    def stop(self):
        """停止后台工作线程"""
        if not self.running:
            return
        
        self.logger.info("Stopping worker thread...")
        self.running = False
        
        if self.worker_thread:
            self.worker_thread.join(timeout=2.0)
            self.logger.info("Worker thread stopped")
    
    def _worker_loop(self):
        """工作线程主循环"""
        self.logger.debug("Worker loop started")
        
        while self.running:
            try:
                # 执行周期性任务
                self._do_work()
                time.sleep(1.0)
                
            except Exception as e:
                self.logger.error(f"Worker error: {e}")
        
        self.logger.debug("Worker loop ended")
    
    def _do_work(self):
        """执行实际工作"""
        # 你的业务逻辑
        pass
    
    def _on_stopping(self, event: SystemStoppingEvent):
        """响应系统停止"""
        self.logger.info(f"Received stop signal: {event.reason}")
        self.stop()
```

---

## 常见问题

### Q: 如何在模块间传递数据？

**A:** 根据数据类型选择：

- **配置/状态数据**: 使用 `StateStore`
- **大对象/临时数据**: 使用 `DataBuffer`
- **实时流数据**: 使用 `StreamChannel`
- **通知/事件**: 使用 `EventBus`

### Q: 如何确保线程安全？

**A:** 核心组件都是线程安全的：

- `EventBus`、`StateStore`、`DataBuffer` 使用锁保护
- `StreamChannel` 使用队列实现
- 自己的数据需要自己加锁

### Q: 如何调试子模块？

**A:**
1. 设置日志级别为 DEBUG: `main.set_log_level("DEBUG")`
2. 在关键位置添加 `self.logger.debug()` 日志
3. 使用 VSCode 调试器断点调试

### Q: 模块初始化失败怎么办？

**A:**
1. 检查导入是否正确
2. 检查核心组件是否传递
3. 查看日志文件中的错误信息
4. 使用 try-except 捕获并记录初始化异常

### Q: 如何测试子模块？

**A:**

```python
# test_your_module.py
from core import EventBus, StateStore, DataBuffer, StreamChannel
from sub.your_module import YourModule

def test_your_module():
    # 创建核心组件
    event_bus = EventBus()
    state_store = StateStore()
    data_buffer = DataBuffer()
    channels = {
        "video_stream": StreamChannel("video", maxsize=2)
    }
    
    # 创建模块实例
    module = YourModule(event_bus, state_store, data_buffer, channels)
    
    # 测试功能
    assert module is not None
    # 更多测试...
```

---

## 参考文档

- [生命周期事件详细文档](LifecycleEvents.md)
- [模型开发指南](ModelDevelopment.md)
- [代码注释规范](CommentStyle.txt)
- 项目 CHANGELOG

---

**最后更新**: 2026/01/07  
**文档版本**: 1.0.0
