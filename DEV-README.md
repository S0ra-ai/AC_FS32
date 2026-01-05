# 开发手册 (Developer Guide)

## 目录

1. [Git Flow 工作流程](#git-flow-工作流程)
2. [Git 提交规范](#git-提交规范)
3. [子模块开发规范](#子模块开发规范)
4. [模型模块开发](#模型模块开发)
5. [代码规范](#代码规范)

---

## Git Flow 工作流程

### 分支说明

本项目采用 Git Flow 工作流，主要分支包括：

- **`main`**: 生产环境分支，始终保持稳定可发布状态
- **`develop`**: 开发主分支，包含最新的开发进度
- **`feature/xxx`**: 功能分支，从 develop 创建
- **`hotfix/xxx`**: 紧急修复分支，从 main 创建
- **`release/x.x.x`**: 发布分支，从 develop 创建

### 开发流程

#### 1. 启动新功能开发

```bash
# 1. 确保本地 develop 分支是最新的
git checkout develop
git pull origin develop

# 2. 创建功能分支（使用下划线分隔单词）
git flow feature start feature_name
# 或手动创建：git checkout -b feature/feature_name develop

# 示例：开发语音识别功能
git flow feature start voice_recognition
```

#### 2. 开发过程中

```bash
# 定期提交代码（遵循提交规范，见下文）
git add .
git commit -m "feat(voice): 添加语音识别基础接口"
# 或者也可以
cz commit

# 定期推送到远程（可选，用于备份和协作）
git push origin feature/feature_name

# 如果 develop 有更新，定期同步
git checkout develop
git pull origin develop
git checkout feature/feature_name
git merge develop
```

#### 3. 功能完成

```bash
# 确保所有改动已提交
git status

# 与 develop 同步最新代码
git checkout develop
git pull origin develop
git checkout feature/feature_name
git merge develop

# 解决冲突（如有）
# ... 解决冲突后提交 ...

# 通知项目负责人进行代码审查
# 发起 Pull Request 或告知 zzc 准备合并
```

---

## Git 提交规范

### Commit Message 格式

采用 **Conventional Commits** 规范：

```
<type>(<scope>): <subject>

<body>

<footer>
```

#### 示例

```
feat(voice): 添加语音识别模块

- 实现 Whisper 模型加载器
- 添加音频预处理功能
- 集成事件总线

Closes #123
```

### Type 类型说明

| Type               | 说明                          | 示例                                  |
| ------------------ | ----------------------------- | ------------------------------------- |
| **feat**     | 新功能                        | `feat(logger): 添加日志轮转功能`    |
| **fix**      | Bug 修复                      | `fix(model): 修复模型加载内存泄漏`  |
| **docs**     | 文档更新                      | `docs(readme): 更新安装说明`        |
| **style**    | 代码格式（不影响功能）        | `style(core): 统一代码缩进为4空格`  |
| **refactor** | 重构（不新增功能，不修复bug） | `refactor(event): 重构事件总线实现` |
| **perf**     | 性能优化                      | `perf(stream): 优化音频流处理性能`  |
| **test**     | 测试相关                      | `test(model): 添加模型加载单元测试` |
| **chore**    | 构建/工具链变动               | `chore(deps): 升级依赖版本`         |
| **build**    | 构建系统变动                  | `build(docker): 更新 Dockerfile`    |
| **ci**       | CI/CD 配置                    | `ci(github): 添加自动化测试流程`    |
| **revert**   | 回滚提交                      | `revert: 回滚 feat(voice) 提交`     |

### Scope 范围说明

推荐使用的 scope：

- **core**: 核心模块 (`src/core/*`)
- **model**: 模型模块 (`src/model/*`)
- **sub**: 子模块 (`src/sub/*`)
- **config**: 配置相关
- **logger**: 日志模块
- **event**: 事件系统
- **voice**: 语音相关
- **视具体模块而定**

### Subject 主题要求

- 使用中文简洁描述（50字以内）
- 使用祈使句，如"添加"而非"添加了"
- 不要以句号结尾
- 首字母小写

### Body 正文（可选）

- 详细描述改动内容
- 说明改动原因和解决方案
- 使用列表说明多个改动点

### Footer 脚注（可选）

- 关闭 Issue: `Closes #123`
- 不兼容变动: `BREAKING CHANGE: xxx`
- 相关 Issue: `Refs #456`

### 提交示例

#### 简单提交

```bash
git commit -m "feat(model): 添加 Whisper 模型自动下载"
git commit -m "fix(logger): 修复日志文件路径错误"
git commit -m "docs(readme): 更新安装依赖说明"
```

#### 详细提交

```bash
git commit -m "feat(event): 实现事件总线优先级队列

- 添加事件优先级属性
- 实现优先级队列排序
- 支持同优先级 FIFO 处理
- 添加单元测试覆盖

Closes #45"
```

### 提交最佳实践

1. **原子提交**: 每次提交只做一件事
2. **频繁提交**: 小步快跑，便于回滚
3. **有意义的提交**: 避免 "update" "fix bug" 等无意义描述
4. **提交前检查**: 使用 `git diff` 确认改动
5. **提交前测试**: 确保代码可运行

---

---

## 子模块开发规范

### 模块结构

子模块统一放置在 `src/sub/` 目录下，命名采用 **小写开头的驼峰命名法**。

```
src/sub/
├── logger/              # 日志模块
│   ├── __init__.py     # 导出 Logger 类
│   ├── events.py       # 模块特定事件定义
│   ├── states.py       # 模块状态常量
│   └── utils.py        # 辅助工具
├── yourModule/         # 你的模块
│   ├── __init__.py
│   ├── events.py
│   └── ...
```

### 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| **模块文件夹** | 小写驼峰 | `voiceRecognition/`, `dataProcessor/` |
| **接口类** | 大写驼峰 | `VoiceRecognition`, `DataProcessor` |
| **配置文件** | 模块名_功能.扩展名 | `logger_config.json`, `voice_settings.yaml` |
| **私有方法** | 下划线前缀 | `_internal_method()` |

### 子模块基类

所有子模块必须继承 `core.init.submod.SubModule` 基类，该基类定义了模块的生命周期和错误处理机制。

#### SubModule 基类接口

```python
from core.init.submod import SubModule

class YourModule(SubModule):
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "YourModule"
    
    def initialize(self, **kwargs) -> None:
        '''初始化模块'''
        pass
    
    def shutdown(self) -> None:
        '''关闭模块'''
        pass
    
    def restart(self, **kwargs) -> None:
        '''重启模块'''
        pass
```

#### 四个核心参数

所有子模块的 `__init__` 方法必须接收以下四个参数：

1. **`eventBus`** (`EventBus`): 事件总线，用于发布和订阅事件
2. **`stateStore`** (`StateStore`): 状态存储，用于持久化模块状态
3. **`dataBuffer`** (`DataBuffer`): 数据缓冲区，用于模块间数据交换
4. **`streamChannel`** (`StreamChannel`): 流通道，用于实时数据流传输

### 模块开发步骤

以开发 `logger` 模块为例：

#### 1. 创建模块目录

```bash
mkdir src/sub/logger
cd src/sub/logger
```

#### 2. 实现接口类

在 `src/sub/logger/__init__.py` 中定义接口：

```python
'''
:brief 日志模块
:author your_name
:date 2026/01/04
:version 1.0.0
'''

import logging
from pathlib import Path
from typing import Optional, Any

from config import CONFIG_PATH
from core.init.submod import SubModule
from .events import LogLevelChangeEvent

logger = logging.getLogger(__name__)


class Logger(SubModule):
    '''
    :brief 日志管理器
    '''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        '''
        :brief 子模块构造函数
        
        :param eventBus: 事件总线，用于发布和订阅事件
        :param stateStore: 状态存储，用于持久化模块状态
        :param dataBuffer: 数据缓冲区，用于模块间数据交换
        :param streamChannel: 流通道，用于实时数据流传输
        '''
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "Logger"
        self.log_dir: Optional[Path] = None
    
    def initialize(self, log_dir: str = "logs", default_level: str = "INFO", **kwargs) -> None:
        '''
        :brief 初始化模块
        
        子类必须实现此方法，执行以下操作：
        1. 加载配置文件
        2. 初始化内部状态
        3. 订阅所需的事件
        4. 设置 self._initialized = True
        
        :param log_dir: 日志目录路径
        :param default_level: 默认日志级别
        :param kwargs: 模块特定的初始化参数
        :raises Exception: 初始化失败时抛出异常
        '''
        try:
            # 1. 加载配置
            self.log_dir = Path(log_dir)
            self.log_dir.mkdir(parents=True, exist_ok=True)
            
            # 2. 初始化内部状态
            self._setup_logging(default_level)
            
            # 3. 订阅事件
            self.subscribe_events()
            
            # 4. 保存状态
            self.stateStore.set("logger_level", default_level)
            self.stateStore.set("logger_dir", str(self.log_dir))
            
            # 5. 标记为已初始化
            self._initialized = True
            
            logger.info(f"Logger module initialized: {log_dir}, level={default_level}")
            
        except Exception as e:
            # 初始化失败视为致命错误
            self.handle_error(e, fatal=True)
            raise
    
    def shutdown(self) -> None:
        '''
        :brief 关闭模块
        
        子类必须实现此方法，执行以下操作：
        1. 取消订阅所有事件
        2. 释放资源（文件句柄、网络连接等）
        3. 保存必要的状态
        4. 设置 self._initialized = False
        '''
        if not self._initialized:
            return
        
        try:
            # 1. 取消订阅事件
            self.unsubscribe_events()
            
            # 2. 释放资源
            logging.shutdown()
            
            # 3. 保存必要的状态（如有需要）
            # self.stateStore.set("some_state", value)
            
            # 4. 标记为未初始化
            self._initialized = False
            
            logger.info("Logger module shutdown")
            
        except Exception as e:
            # 关闭时的错误记录但不抛出
            self.handle_error(e, fatal=False)
    
    def restart(self, log_dir: Optional[str] = None, default_level: Optional[str] = None, **kwargs) -> None:
        '''
        :brief 重启模块
        
        子类必须实现此方法，通常的实现为：
        1. 调用 shutdown() 关闭模块
        2. 调用 initialize(**kwargs) 重新初始化
        
        :param log_dir: 日志目录，None 则使用原值
        :param default_level: 日志级别，None 则使用原值
        :param kwargs: 重启时的初始化参数，如果未提供则使用默认值
        '''
        # 从状态存储获取原值
        level = default_level or self.stateStore.get("logger_level", "INFO")
        target_dir = log_dir or self.stateStore.get("logger_dir", "logs")
        
        # 先关闭再初始化
        self.shutdown()
        self.initialize(log_dir=target_dir, default_level=level, **kwargs)
    
    def subscribe_events(self) -> None:
        '''
        :brief 订阅事件（可选）
        
        子类可以重写此方法来订阅所需的事件。
        建议在 initialize() 方法中调用此方法。
        '''
        self.eventBus.subscribe(LogLevelChangeEvent, self._on_log_level_change)
    
    def unsubscribe_events(self) -> None:
        '''
        :brief 取消订阅事件（可选）
        
        子类可以重写此方法来取消订阅事件。
        建议在 shutdown() 方法中调用此方法。
        '''
        self.eventBus.unsubscribe(LogLevelChangeEvent, self._on_log_level_change)
    
    def _on_log_level_change(self, event: LogLevelChangeEvent) -> None:
        '''
        :brief 处理日志级别变更事件
        '''
        try:
            level_str = event.level.upper()
            level = getattr(logging, level_str, logging.INFO)
            logging.getLogger().setLevel(level)
            
            self.stateStore.set("logger_level", level_str)
            logger.info(f"Log level changed to {level_str}")
            
        except Exception as e:
            # 普通错误，记录日志但不影响系统运行
            self.handle_error(e, fatal=False)
    
    def _setup_logging(self, level_str: str) -> None:
        '''
        :brief 内部方法：配置日志系统
        '''
        # 实现日志配置逻辑
        pass


__all__ = ["Logger"]
```

**关键要点：**

1. **继承 SubModule**：所有子模块必须继承 `SubModule` 基类
2. **四个核心参数**：构造函数必须接收四个标准参数
3. **三个必须方法**：`initialize()`, `shutdown()`, `restart()` 必须实现
4. **事件管理**：通过 `subscribe_events()` 和 `unsubscribe_events()` 管理事件订阅
5. **错误处理**：使用 `self.handle_error(e, fatal=True/False)` 统一错误处理
6. **状态管理**：使用 `self._initialized` 标记模块状态

### 事件系统集成

#### 定义模块事件

在 `src/sub/yourModule/events.py` 中定义模块特定事件：

```python
from dataclasses import dataclass
from core.EventBus import Event

@dataclass
class YourCustomEvent(Event):
    '''你的自定义事件'''
    data: str
    level: int = 0
```

#### 订阅事件

在 `subscribe_events()` 方法中订阅：

```python
def subscribe_events(self) -> None:
    '''订阅事件'''
    self.eventBus.subscribe(SomeEvent, self._on_some_event)
    self.eventBus.subscribe(AnotherEvent, self._on_another_event)

def _on_some_event(self, event: SomeEvent) -> None:
    '''事件处理器'''
    try:
        # 处理事件
        pass
    except Exception as e:
        # 根据错误严重程度决定是否为致命错误
        self.handle_error(e, fatal=False)
```

#### 发布事件

```python
from .events import YourCustomEvent

# 发布事件
self.eventBus.publish(
    YourCustomEvent(
        source=self.module_name,
        data="some data",
        level=1
    )
)
```

### 错误处理策略

#### 普通错误

模块内部捕获并尝试自行恢复，不影响其他模块：

```python
def some_method(self):
    try:
        # 可能出错的操作
        risky_operation()
    except Exception as e:
        # 记录错误日志，不抛出
        self.handle_error(e, fatal=False)
        # 尝试降级处理
        fallback_operation()
```

#### 致命错误

无法恢复的错误，上报主控由其决定是否重启模块：

```python
def critical_method(self):
    try:
        # 关键操作
        critical_operation()
    except Exception as e:
        # 发布致命错误事件
        self.handle_error(e, fatal=True)
        # 致命错误应该抛出，让主控处理
        raise
```

主控收到 `FatalSubsystemErrorEvent` 后会尝试调用模块的 `restart()` 方法重启模块。

### 配置文件管理

**必须从 `config.py` 导入路径：**

```python
from config import CONFIG_PATH, MODEL_PATH, ROOT_PATH

# 配置文件路径
config_file = CONFIG_PATH / "logger_config.json"

# 模型文件路径（如果需要）
model_file = MODEL_PATH / "model_logger" / "xxx.pt"
```

**配置文件命名规范：**

```
config/
├── logger_config.json      # 日志配置
├── logger_filters.yaml     # 日志过滤规则
├── voice_settings.json     # 语音配置
└── init_models.json        # 模型初始化配置（系统自动管理）
```

**如果需要写入主配置，请与 zzc 协商。**

### 模块接口设计原则

> 一个模块具备的功能应尽可能是原子性的，尤其是当多个模块会共用某个功能时。

- **单一职责**: 每个模块只负责一个明确的功能
- **接口清晰**: 对外暴露的接口简洁明了
- **可复用**: 设计时考虑其他模块可能的调用需求
- **低耦合**: 减少对其他模块的依赖
- **错误隔离**: 模块内错误不应影响其他模块

### 子模块开发注意事项

#### 1. 模块间通信

**推荐方式：事件总线**

模块间通信应优先使用事件总线，避免直接相互调用：

```python
# ✅ 推荐：通过事件总线通信
from .events import VoiceDetectedEvent

class VoiceModule(SubModule):
    def on_voice_detected(self, audio_data):
        # 发布事件通知其他模块
        self.eventBus.publish(
            VoiceDetectedEvent(
                source=self.module_name,
                audio_data=audio_data,
                timestamp=time.time()
            )
        )

# ❌ 不推荐：直接调用其他模块
class ProcessModule(SubModule):
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.voice_module = None  # 避免这种直接依赖
```

**数据共享方式：**

- **实时数据流**: 使用 `StreamChannel` 传递音视频等实时数据
- **状态数据**: 使用 `StateStore` 存储和读取共享状态
- **缓冲数据**: 使用 `DataBuffer` 临时缓存需要处理的数据

```python
# 示例：使用 StateStore 共享状态
class ModuleA(SubModule):
    def update_status(self):
        self.stateStore.set("module_a_status", "active")

class ModuleB(SubModule):
    def check_dependency(self):
        status = self.stateStore.get("module_a_status", "unknown")
        if status != "active":
            logger.warning("ModuleA is not active")
```

#### 2. 资源管理

**文件资源：**

```python
def initialize(self, **kwargs) -> None:
    # 打开文件
    self.file_handle = open(self.config_file, 'r')
    self._initialized = True

def shutdown(self) -> None:
    # 必须在 shutdown 中关闭文件
    if hasattr(self, 'file_handle') and self.file_handle:
        self.file_handle.close()
    self._initialized = False
```

**线程资源：**

```python
def initialize(self, **kwargs) -> None:
    self.running = True
    self.worker_thread = threading.Thread(target=self._worker)
    self.worker_thread.start()
    self._initialized = True

def shutdown(self) -> None:
    # 必须停止线程
    self.running = False
    if hasattr(self, 'worker_thread') and self.worker_thread:
        self.worker_thread.join(timeout=5.0)
    self._initialized = False
```

**模型资源：**

```python
def initialize(self, **kwargs) -> None:
    # 使用 ModelManager 加载模型
    from core.ModelManager import get_model_manager
    model_manager = get_model_manager()
    
    model_path = model_manager.get_model_path("model_whisper", "base")
    self.model = load_model(model_path)
    self._initialized = True

def shutdown(self) -> None:
    # 释放模型内存
    if hasattr(self, 'model') and self.model:
        del self.model
        self.model = None
    self._initialized = False
```

#### 3. 配置管理

**配置文件规范：**

```python
from config import CONFIG_PATH
import json

class MyModule(SubModule):
    def initialize(self, **kwargs) -> None:
        # 1. 定义配置文件路径
        self.config_file = CONFIG_PATH / "mymodule_config.json"
        
        # 2. 加载配置（提供默认值）
        self.config = self._load_config()
        
        self._initialized = True
    
    def _load_config(self) -> dict:
        '''加载配置文件'''
        default_config = {
            "enabled": True,
            "threshold": 0.5,
            "max_retries": 3
        }
        
        if not self.config_file.exists():
            # 配置文件不存在，创建默认配置
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            self.config_file.write_text(json.dumps(default_config, indent=4))
            return default_config
        
        try:
            config = json.loads(self.config_file.read_text())
            # 合并默认值
            return {**default_config, **config}
        except json.JSONDecodeError:
            logger.warning(f"Invalid config file, using defaults")
            return default_config
    
    def update_config(self, **updates):
        '''更新配置'''
        self.config.update(updates)
        self.config_file.write_text(json.dumps(self.config, indent=4))
```

#### 4. 日志规范

**模块日志命名：**

```python
import logging

# 使用模块路径作为 logger 名称
logger = logging.getLogger(__name__)  # 推荐
# 或者使用自定义名称
logger = logging.getLogger("sub.mymodule")
```

**日志级别使用：**

```python
class MyModule(SubModule):
    def some_operation(self):
        # DEBUG: 详细的调试信息
        logger.debug(f"Processing item {item_id} with params {params}")
        
        # INFO: 常规操作信息
        logger.info(f"Module initialized successfully")
        
        # WARNING: 警告但不影响功能
        logger.warning(f"Configuration {key} not found, using default")
        
        # ERROR: 错误但模块可以继续运行
        logger.error(f"Failed to process item {item_id}: {error}")
        
        # EXCEPTION: 异常信息（自动记录堆栈）
        try:
            risky_operation()
        except Exception as e:
            logger.exception(f"Unexpected error in operation")
```

#### 5. 性能考虑

**避免阻塞主线程：**

```python
class MyModule(SubModule):
    def initialize(self, **kwargs) -> None:
        # 耗时操作应放在后台线程
        self.worker_thread = threading.Thread(
            target=self._background_task,
            daemon=False  # 非守护线程，确保正常关闭
        )
        self.worker_thread.start()
        self._initialized = True
    
    def _background_task(self):
        '''后台任务'''
        while self.running:
            # 执行耗时操作
            time.sleep(0.1)
```

**使用 StreamChannel 的注意事项：**

```python
# StreamChannel 有 maxsize 限制
# 生产者应该处理队列满的情况

# ✅ 正确：非阻塞写入
try:
    channel.put_nowait(data)
except queue.Full:
    logger.warning("Stream channel is full, dropping frame")

# ✅ 正确：带超时的写入
try:
    channel.put(data, timeout=0.1)
except queue.Full:
    logger.warning("Stream channel timeout")

# ❌ 错误：阻塞写入（可能导致死锁）
channel.put(data)  # 如果队列满会一直阻塞
```

#### 6. 测试建议

**单元测试结构：**

```
src/sub/mymodule/
├── __init__.py
├── events.py
└── test/
    ├── __init__.py
    ├── test_basic.py
    └── test_integration.py
```

**测试模板：**

```python
import unittest
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.DataBuffer import DataBuffer
from sub.mymodule import MyModule


class TestMyModule(unittest.TestCase):
    def setUp(self):
        '''每个测试前执行'''
        self.event_bus = EventBus()
        self.state_store = StateStore()
        self.data_buffer = DataBuffer()
        self.module = MyModule(
            self.event_bus,
            self.state_store,
            self.data_buffer,
            None
        )
    
    def tearDown(self):
        '''每个测试后执行'''
        if self.module._initialized:
            self.module.shutdown()
    
    def test_initialize(self):
        '''测试初始化'''
        self.module.initialize()
        self.assertTrue(self.module._initialized)
    
    def test_shutdown(self):
        '''测试关闭'''
        self.module.initialize()
        self.module.shutdown()
        self.assertFalse(self.module._initialized)


if __name__ == '__main__':
    unittest.main()
```

#### 7. 常见错误和解决方案

**问题 1: 模块初始化顺序依赖**

```python
# ❌ 错误：假设其他模块已经初始化
class ModuleB(SubModule):
    def initialize(self, **kwargs) -> None:
        # 错误！ModuleA 可能还没初始化
        status = self.stateStore.get("module_a_ready")

# ✅ 正确：使用事件通知
class ModuleB(SubModule):
    def initialize(self, **kwargs) -> None:
        self.module_a_ready = False
        self.eventBus.subscribe(ModuleAReadyEvent, self._on_module_a_ready)
        self._initialized = True
    
    def _on_module_a_ready(self, event):
        self.module_a_ready = True
        self._start_processing()
```

**问题 2: 忘记在 shutdown 中释放资源**

```python
# ❌ 错误
class MyModule(SubModule):
    def initialize(self, **kwargs) -> None:
        self.file = open("data.txt", "w")
        self._initialized = True
    
    def shutdown(self) -> None:
        self._initialized = False
        # 忘记关闭文件！

# ✅ 正确
class MyModule(SubModule):
    def shutdown(self) -> None:
        if hasattr(self, 'file') and self.file:
            self.file.close()
        self._initialized = False
```

**问题 3: 事件处理器中的异常未捕获**

```python
# ❌ 错误：异常会影响事件总线
def _on_some_event(self, event):
    risky_operation()  # 可能抛出异常

# ✅ 正确：捕获并处理异常
def _on_some_event(self, event):
    try:
        risky_operation()
    except Exception as e:
        self.handle_error(e, fatal=False)
```

### 模块开发检查清单

开发完成后，使用此清单确保模块符合规范：

- [ ] 继承 `SubModule` 基类
- [ ] 构造函数接收并传递四个标准参数
- [ ] 设置 `self.module_name`
- [ ] 实现 `initialize(**kwargs)` 方法
- [ ] 实现 `shutdown()` 方法
- [ ] 实现 `restart(**kwargs)` 方法
- [ ] 在 `initialize()` 末尾设置 `self._initialized = True`
- [ ] 在 `shutdown()` 末尾设置 `self._initialized = False`
- [ ] 如需使用模型，通过 `ModelManager` 获取路径
- [ ] 使用 `self.handle_error()` 进行错误处理
- [ ] 正确区分普通错误和致命错误
- [ ] 在 `shutdown()` 中释放所有资源（文件、线程、内存等）
- [ ] 配置文件使用 `CONFIG_PATH`
- [ ] 模块间通信优先使用事件总线
- [ ] 事件处理器包含异常处理
- [ ] 日志使用合适的级别
- [ ] 编写了基本的单元测试
- [ ] 添加了必要的文档注释

- **单一职责**: 每个模块只负责一个明确的功能
- **接口清晰**: 对外暴露的接口简洁明了
- **可复用**: 设计时考虑其他模块可能的调用需求
- **低耦合**: 减少对其他模块的依赖
- **错误隔离**: 模块内错误不应影响其他模块

### 生命周期管理

```
┌─────────────┐
│   创建实例  │  __init__(eventBus, stateStore, dataBuffer, streamChannel)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   初始化    │  initialize(**kwargs)
│             │  - 加载配置
│             │  - 订阅事件
│             │  - 初始化状态
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   运行中    │  处理事件、执行任务
│             │  - 普通错误：自行恢复
│             │  - 致命错误：上报主控
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ 关闭/重启   │  shutdown() / restart()
│             │  - 取消订阅
│             │  - 释放资源
│             │  - 保存状态
└─────────────┘
```

### 完整示例

参考 `src/sub/logger/__init__.py` 查看完整实现。

---

## 模型模块开发
对于需要使用外部模型的功能，模型文件统一放在 `src/model/model_xxx/` 目录下，并实现继承自 `core.init.model.ModelLoader` 的加载器类。

**系统会自动扫描、导入并注册所有模型加载器。**

### 在子模块中使用模型

子模块可以通过 `ModelManager` 来查询和使用已注册的模型。

#### 基本用法

```python
from core.ModelManager import get_model_manager

# 获取模型管理器实例
model_manager = get_model_manager()

# 1. 检查模型是否已注册
if model_manager.is_registered("model_whisper"):
    print("Whisper model is available")

# 2. 获取所有已注册的模型
models = model_manager.get_model_list()
print(f"Available models: {models}")

# 3. 验证模型是否存在且有效
if model_manager.verify_model("model_whisper", size="base"):
    print("Model is ready to use")

# 4. 获取模型文件路径
model_path = model_manager.get_model_path("model_whisper", size="base")
print(f"Model path: {model_path}")

# 5. 获取模型所在目录
model_dir = model_manager.get_model_dir("model_whisper")
print(f"Model directory: {model_dir}")

# 6. 获取模型支持的尺寸
sizes = model_manager.get_supported_sizes("model_whisper")
print(f"Supported sizes: {sizes}")

# 7. 获取模型的完整信息
info = model_manager.get_model_info("model_whisper")
print(f"Model info: {info}")
```

#### 在子模块中集成模型

```python
from core.init.submod import SubModule
from core.ModelManager import get_model_manager
import logging

logger = logging.getLogger(__name__)


class VoiceRecognition(SubModule):
    '''语音识别模块'''
    
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "VoiceRecognition"
        self.model = None
        self.model_manager = get_model_manager()
    
    def initialize(self, model_name: str = "model_whisper", model_size: str = "base", **kwargs) -> None:
        '''初始化语音识别模块'''
        try:
            # 1. 检查模型是否已注册
            if not self.model_manager.is_registered(model_name):
                raise RuntimeError(f"Model '{model_name}' is not registered")
            
            # 2. 验证模型是否可用
            if not self.model_manager.verify_model(model_name, size=model_size):
                raise RuntimeError(f"Model '{model_name}' (size={model_size}) is not available")
            
            # 3. 获取模型路径并加载
            model_path = self.model_manager.get_model_path(model_name, size=model_size)
            logger.info(f"Loading model from: {model_path}")
            
            # 4. 加载模型（使用实际的模型加载库）
            import whisper
            model_dir = self.model_manager.get_model_dir(model_name)
            self.model = whisper.load_model(model_size, download_root=str(model_dir))
            
            # 5. 标记为已初始化
            self._initialized = True
            logger.info(f"VoiceRecognition initialized with {model_name} ({model_size})")
            
        except Exception as e:
            self.handle_error(e, fatal=True)
            raise
    
    def shutdown(self) -> None:
        '''关闭模块'''
        if not self._initialized:
            return
        
        try:
            # 释放模型资源
            if self.model is not None:
                del self.model
                self.model = None
            
            self._initialized = False
            logger.info("VoiceRecognition shutdown")
            
        except Exception as e:
            self.handle_error(e, fatal=False)
    
    def restart(self, **kwargs) -> None:
        '''重启模块'''
        self.shutdown()
        self.initialize(**kwargs)
```

#### ModelManager API 参考

| 方法 | 说明 | 返回值 |
|------|------|--------|
| `is_registered(model_name)` | 检查模型是否已注册 | `bool` |
| `get_model_list()` | 获取所有已注册的模型名称 | `List[str]` |
| `get_model_dir(model_name)` | 获取模型所在目录 | `Optional[Path]` |
| `get_model_path(model_name, size, extension)` | 获取模型文件完整路径 | `Optional[Path]` |
| `verify_model(model_name, size, load)` | 验证模型是否存在且有效 | `bool` |
| `get_supported_sizes(model_name)` | 获取模型支持的所有尺寸 | `List[str]` |
| `get_default_size(model_name)` | 获取模型的默认尺寸 | `Optional[str]` |
| `get_model_info(model_name)` | 获取模型的完整信息 | `Optional[Dict]` |

#### 最佳实践

1. **在 initialize() 中验证模型**：确保模型可用后再加载
2. **使用 get_model_dir() 获取目录**：模型库通常需要目录路径而不是文件路径
3. **处理模型不存在的情况**：提供友好的错误提示
4. **在 shutdown() 中释放模型**：及时释放内存资源

---

## 模型模块开发
### 概述

对于需要使用外部模型的功能，模型文件统一放在 `src/model/model_xxx/` 目录下，并实现继承自 `core.init.model.ModelLoader` 的加载器类。

**系统会自动扫描、导入并注册所有模型加载器。**

### 开发步骤

#### 1. 创建模型目录

```bash
mkdir src/model/model_yourmodel
cd src/model/model_yourmodel
```

#### 2. 实现 ModelLoader 子类

在 `src/model/model_yourmodel/__init__.py` 中：

```python
'''
:brief YourModel 模型加载器
:author your_name
:date 2026/01/04
'''

import logging
from pathlib import Path
from typing import Optional, List, Any

from core.init.model import ModelLoader as BaseModelLoader

logger = logging.getLogger("yourmodel-loader")
DEFAULT_SIZE = "base"


class ModelLoader(BaseModelLoader):
    '''
    :brief YourModel 模型加载与管理器
    '''
  
    # 必须：设置模型名称
    model_name = "model_yourmodel"
  
    # 可选：设置默认尺寸
    default_size = DEFAULT_SIZE
  
    _SUPPORTED_SIZES = ["tiny", "base", "small", "medium", "large"]
  
    def __init__(self):
        super().__init__()
        self.model_dir = Path(__file__).resolve().parent
        logger.debug(f"Model dir: {self.model_dir}")
  
    def initialize(
        self,
        *,
        first_start: bool,
        default_size: Optional[str],
        verify_by_loading: bool,
        event_bus: Optional[Any] = None,
    ) -> None:
        '''必须实现：模型初始化入口'''
        size = default_size or self.default_size
    
        if first_start:
            # 首次启动：下载并验证
            self.install(size)
            self.verify(size, load=verify_by_loading)
        else:
            # 非首次：检查是否存在
            _, ok = self.verify(size, load=False)
            if not ok:
                logger.info(f"Model missing, installing: {size}")
                self.install(size)
  
    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> tuple[str, bool]:
        '''必须实现：验证模型完整性'''
        model_path = self.model_dir / f"{size}.pt"
    
        if not model_path.exists():
            logger.warning(f"Model not found: {model_path}")
            return (size, False)
    
        if load:
            # 可选：加载模型验证
            try:
                # your_library.load_model(model_path)
                return (size, True)
            except Exception as e:
                logger.error(f"Verification failed: {e}")
                return (size, False)
    
        return (size, True)
  
    def get_allSizes(self) -> List[str]:
        '''可选：返回支持的模型尺寸'''
        return self._SUPPORTED_SIZES.copy()
  
    def install(self, size: Optional[str] = None) -> tuple[str, bool]:
        '''可选：下载模型'''
        try:
            logger.info(f"Installing model: {size}")
            # your_library.download_model(size, download_dir=self.model_dir)
            return (size, True)
        except Exception as e:
            logger.error(f"Installation failed: {e}")
            return (size, False)
```



### ModelLoader 接口说明

#### 必须实现的方法

| 方法             | 说明           | 返回值               |
| ---------------- | -------------- | -------------------- |
| `initialize()` | 模型初始化入口 | `None`             |
| `verify()`     | 验证模型完整性 | `(size, is_valid)` |

#### 可选实现的方法

| 方法               | 说明               | 返回值              | 默认行为                     |
| ------------------ | ------------------ | ------------------- | ---------------------------- |
| `get_allSizes()` | 获取支持的尺寸列表 | `List[str]`       | 返回 `[]`                  |
| `install()`      | 下载/安装模型      | `(size, success)` | 抛出 `NotImplementedError` |

#### 必须设置的属性

| 属性             | 类型              | 说明         | 示例                      |
| ---------------- | ----------------- | ------------ | ------------------------- |
| `model_name`   | `str`           | 模型唯一标识 | `"model_yourmodel"`     |
| `default_size` | `Optional[str]` | 默认模型尺寸 | `"base"`                |
| `model_dir`    | `Path`          | 模型文件目录 | `Path(__file__).parent` |

### 完整示例

参考 `src/model/model_whisper/__init__.py` 或查看 [模型开发指南](model/README_模型开发指南.md)。

---

## 代码规范

### Python 代码风格

1. **遵循 PEP 8** 规范
2. **缩进**: 4 个空格
3. **行宽**: 不超过 100 字符（注释/文档可适当放宽）
4. **引号**: 优先使用双引号 `"`
5. **类型注解**: 所有公共接口必须添加类型注解

### 文档注释

使用自定义的文档注释格式：

```python
def process_data(
    data: List[str],
    mode: str = "fast"
) -> Dict[str, Any]:
    '''
    :brief 处理数据
  
    :param data: 输入数据列表
    :param mode: 处理模式，可选 'fast' 或 'accurate'
    :return: 处理结果字典
    :raises ValueError: 当 mode 不合法时
    '''
    pass
```

### 日志规范

```python
import logging

logger = logging.getLogger(__name__)

# 日志级别使用
logger.debug("详细调试信息")
logger.info("常规信息")
logger.warning("警告信息")
logger.error("错误信息")
logger.exception("异常信息（自动记录堆栈）")
```



---

## 常见问题 FAQ

### Git 相关

#### Q: 如何选择合适的分支名称？

**A**: 使用英文，下划线分隔，描述功能，例如：
- `voice_recognition` - 语音识别
- `data_visualization` - 数据可视化
- `performance_optimization` - 性能优化

#### Q: 合并冲突怎么办？

**A**:
```bash
# 1. 查看冲突文件
git status

# 2. 手动解决冲突（编辑文件）
# 3. 标记为已解决
git add <冲突文件>

# 4. 继续合并
git commit
```

### 子模块相关

#### Q: 什么时候应该创建新的子模块？

**A**: 符合以下条件之一：
- 功能相对独立，可复用
- 可能被多个其他模块调用
- 功能足够原子化

#### Q: 如何迁移现有子模块到 SubModule 基类？

**A**: 按以下步骤迁移：

1. **导入基类**
```python
from core.init.submod import SubModule
```

2. **修改类定义**
```python
# 旧版本
class YourModule:
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        self.eventBus = eventBus
        # ...

# 新版本
class YourModule(SubModule):
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "YourModule"
        # ...
```

3. **确保方法签名匹配**
```python
def initialize(self, **kwargs) -> None:
    # 初始化逻辑
    pass

def shutdown(self) -> None:
    # 关闭逻辑
    pass

def restart(self, **kwargs) -> None:
    # 重启逻辑
    pass
```

4. **更新错误处理**
```python
# 旧方式
try:
    risky_operation()
except Exception as e:
    logger.error(f"Error: {e}")

# 新方式
try:
    risky_operation()
except Exception as e:
    self.handle_error(e, fatal=False)  # 或 fatal=True
```

完整迁移示例请参考 `src/sub/logger/__init__.py`

#### Q: 如何判断错误是否为致命错误？

**A**: 致命错误通常是指：
- 无法继续提供核心功能
- 资源完全耗尽
- 配置严重错误导致无法启动
- 依赖的外部服务完全不可用

普通错误应尽量在模块内部处理和恢复。

#### Q: subscribe_events 是必须实现的吗？

**A**: 不是必须的，但推荐将事件订阅逻辑分离出来便于维护。如果模块不需要订阅事件，可以不重写此方法。

#### Q: 模块重启后状态会丢失吗？

**A**: 不会，应该在 `shutdown()` 中将关键状态保存到 `stateStore`，在 `initialize()` 中从 `stateStore` 恢复状态。

### 模型模块相关

#### Q: 模型文件太大，如何管理？

**A**: 
- 模型文件不应提交到 Git，添加到 `.gitignore`
- 在 `requirements.txt` 中注明依赖
- 在 README 中说明如何获取模型

#### Q: 如何添加新的模型尺寸？

**A**: 在 ModelLoader 子类中更新 `_SUPPORTED_SIZES` 列表即可，系统会自动识别。

### 配置相关

#### Q: 如何处理配置文件冲突？

**A**:
- 使用模块独立的配置文件（`模块名_xxx.json`）
- 如需修改主配置，与 zzc 协商
- 配置文件变动需在 commit message 中说明

#### Q: 配置文件应该放在哪里？

**A**: 
- 使用 `from config import CONFIG_PATH` 获取配置目录
- 配置文件命名：`模块名_功能.扩展名`
- 模型文件使用 `MODEL_PATH`

---

## 附录

### 子模块迁移检查清单

使用此清单确保子模块正确迁移到新架构：

- [ ] 类继承 `SubModule`
- [ ] 调用 `super().__init__()` 并传递四个参数
- [ ] 设置 `self.module_name`
- [ ] 实现 `initialize(**kwargs)`
- [ ] 实现 `shutdown()`
- [ ] 实现 `restart(**kwargs)`
- [ ] 实现 `subscribe_events()` (如需订阅事件)
- [ ] 实现 `unsubscribe_events()` (如需取消订阅)
- [ ] 使用 `self.handle_error()` 统一错误处理
- [ ] 区分普通错误 (`fatal=False`) 和致命错误 (`fatal=True`)
- [ ] 在 `initialize()` 末尾设置 `self._initialized = True`
- [ ] 在 `shutdown()` 末尾设置 `self._initialized = False`
- [ ] 在 `initialize()` 中调用 `subscribe_events()`
- [ ] 在 `shutdown()` 中调用 `unsubscribe_events()`
- [ ] 错误处理包装在 try-except 块中
- [ ] 关键状态保存到 `stateStore`

### 参考资源

- **Logger 模块实现**: `src/sub/logger/__init__.py`
- **SubModule 基类**: `src/core/init/submod.py`
- **模型开发指南**: `src/model/README_模型开发指南.md`
- **公共事件定义**: `src/core/pub/event/`
- **公共状态定义**: `src/core/pub/states.py`

---

## 状态键规范

### 命名格式

状态键使用分层的点分格式：`module.feature.property`

```python
# 示例
KEY_LOGGER_LEVEL = "logger.level"
KEY_HAL_CAMERA_DEVICE_ID = "hal.camera.device_id"
KEY_SYSTEM_INITIALIZED = "system.initialized"
```

### 定义规范

状态键的注释应放在定义上方：

```python
# type: str - 当前日志级别 (DEBUG|INFO|WARNING|ERROR|CRITICAL)
KEY_LOGGER_LEVEL = "logger.level"

# type: int - 日志文件最大大小（字节）
KEY_LOGGER_MAX_BYTES = "logger.max_bytes"

# type: bool - 系统是否已初始化
KEY_SYSTEM_INITIALIZED = "system.initialized"
```

### 类型定义

使用 `Literal` 类型定义枚举值：

```python
from typing import Literal

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

def set_log_level(level: LogLevel) -> None:
    state_store.set(KEY_LOGGER_LEVEL, level)
```

### 使用方法

```python
# 导入状态键
from core.pub.states import (
    KEY_SYSTEM_INITIALIZED,
    KEY_SYSTEM_RUNNING,
)

# 设置状态
state_store.set(KEY_SYSTEM_INITIALIZED, True)

# 查询状态
is_initialized = state_store.get(KEY_SYSTEM_INITIALIZED, False)
```

### 定义新状态键

在模块的 `states.py` 中：

```python
'''模块状态键定义'''
from typing import Literal

# type: bool - 模块是否启用
KEY_MYMODULE_ENABLED = "mymodule.enabled"

# type: str - 模块工作模式 (auto|manual)
KEY_MYMODULE_MODE = "mymodule.mode"

ModuleMode = Literal["auto", "manual"]

DEFAULT_ENABLED = True
DEFAULT_MODE = "auto"
```

---

**最后更新**: 2026-01-04
