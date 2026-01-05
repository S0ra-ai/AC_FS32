# 子模块开发手册

本文档面向子模块开发者，提供开发规范和指南。

## 目录

1. [开发流程](#开发流程)
2. [子模块开发规范](#子模块开发规范)
3. [模型模块开发](#模型模块开发)
4. [代码规范](#代码规范)
5. [状态键规范](#状态键规范)
6. [常见问题](#常见问题)

---

## 开发流程

### Git 提交规范

采用 **Conventional Commits** 规范：

```
<type>(<scope>): <subject>
```

#### Type 类型说明

| Type | 说明 | 示例 |
|------|------|------|
| **feat** | 新功能 | `feat(logger): 添加日志轮转功能` |
| **fix** | Bug 修复 | `fix(model): 修复模型加载内存泄漏` |
| **docs** | 文档更新 | `docs(readme): 更新安装说明` |
| **refactor** | 重构 | `refactor(event): 重构事件总线实现` |
| **perf** | 性能优化 | `perf(stream): 优化音频流处理性能` |
| **test** | 测试相关 | `test(model): 添加模型加载单元测试` |

#### Scope 范围说明

- **core**: 核心模块 (`src/core/*`)
- **model**: 模型模块 (`src/model/*`)
- **sub**: 子模块 (`src/sub/*`)
- **logger**: 日志模块
- **event**: 事件系统

#### 提交示例

```bash
git commit -m "feat(model): 添加 Whisper 模型自动下载"
git commit -m "fix(logger): 修复日志文件路径错误"
git commit -m "refactor(event): 优化事件订阅机制"
```

---

## 子模块开发规范

### 模块结构

子模块统一放置在 `src/sub/` 目录下，命名采用小写驼峰命名法。

```
src/sub/
├── logger/              # 日志模块
│   ├── __init__.py     # 导出 Logger 类
│   ├── events.py       # 模块特定事件定义
│   ├── states.py       # 模块状态键定义
│   └── utils.py        # 辅助工具
└── yourModule/         # 你的模块
    ├── __init__.py
    ├── events.py
    └── states.py
```

### 命名规范

| 类型 | 规范 | 示例 |
|------|------|------|
| **模块文件夹** | 小写驼峰 | `voiceRecognition/`, `dataProcessor/` |
| **接口类** | 大写驼峰 | `VoiceRecognition`, `DataProcessor` |
| **私有方法** | 下划线前缀 | `_internal_method()` |

### 子模块基类

所有子模块必须继承 `core.init.submod.SubModule` 基类。

```python
from core.init.submod import SubModule

class YourModule(SubModule):
    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "YourModule"
    
    def initialize(self, **kwargs) -> None:
        '''初始化模块'''
        # 初始化逻辑
        self.subscribe_events()
        self._initialized = True
    
    def shutdown(self) -> None:
        '''关闭模块'''
        self.unsubscribe_events()
        self._initialized = False
    
    def restart(self, **kwargs) -> None:
        '''重启模块'''
        self.shutdown()
        self.initialize(**kwargs)
    
    def subscribe_events(self) -> None:
        '''订阅事件（可选）'''
        # self.eventBus.subscribe(SomeEvent, self._handle_event)
        pass
    
    def unsubscribe_events(self) -> None:
        '''取消订阅事件（可选）'''
        # self.eventBus.unsubscribe(SomeEvent, self._handle_event)
        pass
```

### 四个核心参数

所有子模块的 `__init__` 方法必须接收：

1. **`eventBus`** (`EventBus`): 事件总线，用于发布和订阅事件
2. **`stateStore`** (`StateStore`): 状态存储，用于持久化模块状态
3. **`dataBuffer`** (`DataBuffer`): 数据缓冲区，用于模块间数据交换
4. **`streamChannel`** (`StreamChannel`): 流通道，用于实时数据流传输

### 错误处理

使用 `handle_error()` 方法统一错误处理：

```python
try:
    risky_operation()
except Exception as e:
    # 普通错误，模块继续运行
    self.handle_error(e, fatal=False)
    
    # 致命错误，触发模块重启
    # self.handle_error(e, fatal=True)
```

### 事件定义

在 `events.py` 中定义模块特定事件：

```python
'''模块事件定义'''
from dataclasses import dataclass
from core.EventBus import Event

@dataclass
class YourModuleEvent(Event):
    '''你的模块事件'''
    action: str
    data: dict
```

### 状态键定义

在 `states.py` 中定义模块状态键：

```python
'''模块状态键定义'''
from typing import Literal

# type: bool - 模块是否启用
KEY_MYMODULE_ENABLED = "mymodule.enabled"

# type: str - 模块工作模式 (auto|manual)
KEY_MYMODULE_MODE = "mymodule.mode"

ModuleMode = Literal["auto", "manual"]

# 默认值
DEFAULT_ENABLED = True
DEFAULT_MODE = "auto"
```

---

## 模型模块开发

### 模型结构

模型模块放置在 `src/model/` 目录下，以 `model_` 为前缀。

```
src/model/
└── model_yourmodel/
    ├── __init__.py      # 导出 ModelLoader
    └── README.md        # 模型说明
```

### ModelLoader 基类

所有模型模块必须继承 `core.init.model.ModelLoader` 基类。

```python
from pathlib import Path
from typing import Optional, List
from core.init.model import ModelLoader

class YourModelLoader(ModelLoader):
    def __init__(self):
        super().__init__()
        
        # 必须设置的属性
        self.model_name = "model_yourmodel"
        self.default_size = "base"
        self.model_dir = Path(__file__).parent
        
        # 可选：支持的模型尺寸
        self._SUPPORTED_SIZES = ["tiny", "base", "large"]
    
    def initialize(self) -> None:
        '''必须实现：初始化模型'''
        for size in self._SUPPORTED_SIZES:
            _, ok = self.verify(size, load=False)
            if not ok:
                self.install(size)
    
    def verify(self, size: Optional[str] = None, load: bool = False) -> tuple[str, bool]:
        '''必须实现：验证模型完整性'''
        model_path = self.model_dir / f"{size}.pt"
        
        if not model_path.exists():
            return (size, False)
        
        if load:
            # 可选：加载模型验证
            try:
                # your_library.load_model(model_path)
                return (size, True)
            except Exception:
                return (size, False)
        
        return (size, True)
    
    def get_allSizes(self) -> List[str]:
        '''可选：返回支持的模型尺寸'''
        return self._SUPPORTED_SIZES.copy()
    
    def install(self, size: Optional[str] = None) -> tuple[str, bool]:
        '''可选：下载模型'''
        try:
            # your_library.download_model(size, download_dir=self.model_dir)
            return (size, True)
        except Exception:
            return (size, False)
```

### 必须实现的方法

| 方法 | 说明 | 返回值 |
|------|------|--------|
| `initialize()` | 模型初始化入口 | `None` |
| `verify()` | 验证模型完整性 | `(size, is_valid)` |

### 必须设置的属性

| 属性 | 类型 | 说明 | 示例 |
|------|------|------|------|
| `model_name` | `str` | 模型唯一标识 | `"model_yourmodel"` |
| `default_size` | `Optional[str]` | 默认模型尺寸 | `"base"` |
| `model_dir` | `Path` | 模型文件目录 | `Path(__file__).parent` |

---

## 代码规范

### Python 代码风格

1. **遵循 PEP 8** 规范
2. **缩进**: 4 个空格
3. **行宽**: 不超过 100 字符
4. **引号**: 优先使用双引号 `"`
5. **类型注解**: 所有公共接口必须添加类型注解

### 文档注释

```python
def process_data(data: List[str], mode: str = "fast") -> Dict[str, Any]:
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

## 状态键规范

### 命名格式

状态键使用分层的点分格式：`module.feature.property`

```python
KEY_LOGGER_LEVEL = "logger.level"
KEY_HAL_CAMERA_DEVICE_ID = "hal.camera.device_id"
KEY_SYSTEM_INITIALIZED = "system.initialized"
```

### 定义规范

状态键的注释应放在定义上方，格式为 `# type: <类型> - <说明>`：

```python
# type: str - 当前日志级别 (DEBUG|INFO|WARNING|ERROR|CRITICAL)
KEY_LOGGER_LEVEL = "logger.level"

# type: int - 日志文件最大大小（字节）
KEY_LOGGER_MAX_BYTES = "logger.max_bytes"

# type: bool - 系统是否已初始化
KEY_SYSTEM_INITIALIZED = "system.initialized"
```

### 公共状态键

系统公共状态键定义在 `core.pub.states` 中，按模块分类：

```python
from core.pub.states import (
    # System states
    KEY_SYSTEM_INITIALIZED,
    KEY_SYSTEM_RUNNING,
    
    # HAL states
    KEY_HAL_CAMERA_AVAILABLE,
    KEY_HAL_MICROPHONE_AVAILABLE,
    
    # Model Manager states
    KEY_MODEL_MANAGER_INITIALIZED,
    KEY_MODEL_MANAGER_AVAILABLE,
)
```

### 使用方法

```python
# 设置状态
state_store.set(KEY_SYSTEM_INITIALIZED, True)

# 查询状态
is_initialized = state_store.get(KEY_SYSTEM_INITIALIZED, False)
```

---

## 常见问题

### 子模块相关

#### Q: 什么时候应该创建新的子模块？

**A**: 符合以下条件之一：
- 功能相对独立，可复用
- 可能被多个其他模块调用
- 功能足够原子化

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

---

## 参考资源

- **Logger 模块实现**: `src/sub/logger/__init__.py`
- **SubModule 基类**: `src/core/init/submod.py`
- **ModelLoader 基类**: `src/core/init/model.py`
- **公共事件定义**: `src/core/pub/event/`
- **公共状态定义**: `src/core/pub/states/`

---

**最后更新**: 2026-01-05
