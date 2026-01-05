# 模型开发指南

## 概述

本项目实现了基于类继承的模型自动注册机制。只需在 `src/model/` 目录下创建符合规范的模型包，系统会自动扫描、导入并注册所有模型加载器。

## 快速开始

### 1. 创建模型包

在 `src/model/` 目录下创建一个以 `model_` 为前缀的文件夹，例如：

```
src/model/
├── model_whisper/       # 已有的 Whisper 模型
└── model_xxx/           # 你的新模型
    ├── __init__.py      # 必须包含继承 ModelLoader 的类
    ├── requirements.txt # 可选：模型依赖
    └── ...              # 其他模型文件
```

### 2. 实现 ModelLoader 子类

在 `model_xxx/__init__.py` 中，继承 `core.init.model.ModelLoader` 基类：

```python
from core.init.model import ModelLoader as BaseModelLoader
from typing import Optional, Any, List
from pathlib import Path
import logging

logger = logging.getLogger("your-model-loader")


class ModelLoader(BaseModelLoader):
    '''
    你的模型加载器
    '''
    
    # 必须：设置模型名称（用于配置文件标识）
    model_name = "model_xxx"
    
    # 可选：设置默认模型尺寸
    default_size = "base"
    
    def __init__(self):
        super().__init__()
        # 设置模型文件存储目录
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
        '''
        必须实现：模型初始化逻辑
        
        :param first_start: 是否首次启动（首次启动通常需要下载模型）
        :param default_size: 配置文件指定的模型尺寸
        :param verify_by_loading: 是否通过实际加载来验证模型
        :param event_bus: 事件总线，用于发布错误事件等
        '''
        # 实现你的初始化逻辑
        if first_start:
            # 首次启动：下载和验证模型
            self.install(default_size)
            self.verify(default_size, load=verify_by_loading)
        else:
            # 非首次启动：仅验证模型是否存在
            _, ok = self.verify(default_size, load=False)
            if not ok:
                logger.warning(f"Model missing, re-installing...")
                self.install(default_size)
    
    def verify(
        self, size: Optional[str] = None, load: bool = False
    ) -> tuple[str, bool]:
        '''
        必须实现：验证模型完整性
        
        :param size: 模型尺寸，None 表示验证所有
        :param load: 是否加载模型进行深度验证
        :return: (模型尺寸, 是否有效)
        '''
        # 实现验证逻辑
        model_path = self.model_dir / f"{size}.pt"
        
        if not model_path.exists():
            logger.warning(f"Model not found: {model_path}")
            return (size, False)
        
        if load:
            # 可选：尝试加载模型验证完整性
            try:
                # your_library.load_model(model_path)
                return (size, True)
            except Exception as e:
                logger.error(f"Model verification failed: {e}")
                return (size, False)
        
        return (size, True)
    
    def get_allSizes(self) -> List[str]:
        '''
        可选：返回支持的所有模型尺寸
        '''
        return ["tiny", "base", "small", "medium", "large"]
    
    def install(self, size: Optional[str] = None) -> tuple[str, bool]:
        '''
        可选：下载/安装模型
        '''
        try:
            # 实现下载逻辑
            logger.info(f"Installing model: {size}")
            # your_library.download_model(size, download_dir=self.model_dir)
            return (size, True)
        except Exception as e:
            logger.error(f"Failed to install model: {e}")
            return (size, False)
```

### 3. 配置模型

模型会自动在配置文件中注册。首次运行后，会在 `config/models.json` 中生成配置：

```json
{
    "first_start": false,
    "verify_by_loading": true,
    "models": {
        "model_whisper": {
            "default_size": "base"
        },
        "model_xxx": {
            "default_size": "base"
        }
    }
}
```

你可以修改 `default_size` 来指定不同的模型尺寸。

## ModelLoader 基类接口说明

### 必须实现的方法

#### `initialize()`
```python
def initialize(
    self,
    *,
    first_start: bool,
    default_size: Optional[str],
    verify_by_loading: bool,
    event_bus: Optional["EventBus"] = None,
) -> None:
```
- **用途**: 模型的主初始化入口
- **参数说明**:
  - `first_start`: 是否首次启动，首次启动通常需要下载模型
  - `default_size`: 配置文件中指定的模型尺寸
  - `verify_by_loading`: 是否通过实际加载模型来验证（较慢但更可靠）
  - `event_bus`: 事件总线实例，可用于发布错误事件

#### `verify()`
```python
def verify(
    self, size: Optional[str] = None, load: bool = False
) -> tuple[str, bool]:
```
- **用途**: 验证模型文件是否存在且完整
- **参数说明**:
  - `size`: 要验证的模型尺寸，`None` 表示验证所有尺寸
  - `load`: 是否实际加载模型进行深度验证
- **返回**: `(模型尺寸, 是否有效)`

### 可选实现的方法

#### `get_allSizes()`
```python
def get_allSizes(self) -> List[str]:
```
- **用途**: 返回该模型支持的所有尺寸列表
- **默认实现**: 返回空列表 `[]`

#### `install()`
```python
def install(self, size: Optional[str] = None) -> tuple[str, bool]:
```
- **用途**: 下载或安装模型
- **参数说明**:
  - `size`: 要安装的模型尺寸，`None` 表示安装所有
- **返回**: `(模型尺寸, 是否成功)`
- **默认实现**: 抛出 `NotImplementedError`

### 必须设置的类属性

#### `model_name`
```python
model_name: str = "model_xxx"
```
- **用途**: 模型的唯一标识符，用于配置文件和日志
- **默认值**: 空字符串（建议显式设置）

#### `default_size` (可选)
```python
default_size: Optional[str] = "base"
```
- **用途**: 模型的默认尺寸
- **默认值**: `None`

### 实例属性

#### `model_dir`
```python
self.model_dir: Optional[Path] = None
```
- **用途**: 模型文件的存储目录
- **建议**: 在 `__init__()` 中设置为 `Path(__file__).resolve().parent`

## 工作原理

### 自动扫描流程

1. **扫描阶段**: `core.init.model.discover_and_register_models()` 扫描 `src/model/` 目录
2. **导入阶段**: 自动导入所有 `model_xxx/` 包
3. **注册阶段**: 通过反射机制找到所有继承 `ModelLoader` 的子类
4. **实例化阶段**: 创建加载器实例并注册到 `MODEL_REGISTRY`
5. **初始化阶段**: 根据配置文件依次调用每个模型的 `initialize()` 方法

### 配置文件管理

- **路径**: `config/models.json`
- **自动生成**: 首次运行时自动创建
- **自动更新**: 新增模型会自动添加到配置文件
- **可手动编辑**: 可以修改模型尺寸等参数

## 事件总线集成

如果需要在模型初始化过程中发布事件（如错误通知），可以使用传入的 `event_bus` 参数：

```python
def initialize(self, *, event_bus=None, **kwargs):
    try:
        # 初始化逻辑
        pass
    except Exception as e:
        if event_bus:
            from core.pub.event import ExternalErrorEvent
            event_bus.publish(
                ExternalErrorEvent(
                    source=self.model_name,
                    message="Model initialization failed",
                    detail=str(e),
                    provider="your_provider",
                )
            )
```

## 向后兼容

虽然推荐使用新的基于类的注册方式，但旧的函数式注册方式仍然支持：

```python
from core.init.model import register_model

def my_initializer(**kwargs):
    # 初始化逻辑
    pass

register_model(
    name="my_model",
    initializer=my_initializer,
    default_size="base",
)
```

## 参考示例

完整的实现示例请参考 `src/model/model_whisper/__init__.py`。

## 常见问题

### Q: 模型没有被自动注册？
A: 检查以下几点：
1. 文件夹名称是否以 `model_` 开头
2. 是否包含 `__init__.py` 文件
3. 是否有继承 `ModelLoader` 的类
4. 类名是否为 `ModelLoader`（推荐）或在类中设置了 `model_name` 属性

### Q: 如何调试模型加载过程？
A: 设置日志级别为 DEBUG：
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Q: 可以有多个 ModelLoader 子类吗？
A: 可以，但建议每个模型包只有一个主加载器类，使用清晰的 `model_name` 区分。

## 进阶用法

### 自定义模型目录

如果需要从非默认目录加载模型：

```python
from pathlib import Path
from core.init.model import discover_and_register_models

custom_dir = Path("/path/to/custom/models")
discover_and_register_models(model_root=custom_dir)
```

### 程序化访问注册表

```python
from core.init.model import MODEL_REGISTRY

# 查看所有已注册的模型
for spec in MODEL_REGISTRY.values():
    print(f"Model: {spec.name}, Default size: {spec.default_size}")
```

## 如何调用模型

### 通过 ModelManager 调用

`ModelManager` 是访问已注册模型的推荐方式。它提供了统一的接口来获取模型信息和路径。

#### 获取 ModelManager 实例

```python
from core import get_model_manager, is_model_manager_available

# 检查 ModelManager 是否可用
if is_model_manager_available():
    manager = get_model_manager()
else:
    print("ModelManager 不可用")
```

#### 常用 API

```python
from core import get_model_manager

manager = get_model_manager()

# 1. 获取所有已注册的模型列表
models = manager.get_model_list()
print(f"已注册模型: {models}")  # ['model_whisper', ...]

# 2. 检查模型是否已注册
if manager.is_registered("model_whisper"):
    print("model_whisper 已注册")

# 3. 获取模型目录
model_dir = manager.get_model_dir("model_whisper")
print(f"模型目录: {model_dir}")  # Path('e:/Project/AC_FS32/src/model/model_whisper')

# 4. 获取模型文件路径
model_path = manager.get_model_path("model_whisper", size="base")
print(f"模型路径: {model_path}")  # Path('.../model_whisper/base.pt')

# 5. 获取模型默认尺寸
default_size = manager.get_default_size("model_whisper")
print(f"默认尺寸: {default_size}")  # 'base'

# 6. 获取支持的所有尺寸
sizes = manager.get_supported_sizes("model_whisper")
print(f"支持的尺寸: {sizes}")  # ['tiny', 'base', 'small', 'medium', 'large']

# 7. 验证模型文件
is_valid = manager.verify_model("model_whisper", size="base", load=False)
print(f"模型有效: {is_valid}")

# 8. 获取模型完整信息
info = manager.get_model_info("model_whisper")
print(f"模型信息: {info}")
# {
#     'name': 'model_whisper',
#     'dir': Path('...'),
#     'default_size': 'base',
#     'supported_sizes': ['tiny', 'base', ...],
#     'default_path': Path('...')
# }
```

### 在子模块中使用模型

子模块（如 VoiceRecognition）通常需要在初始化时加载模型：

```python
from core import get_model_manager, is_model_manager_available
from sub.logger import Logger

logger = Logger.get_logger("MyModule")

class MyModule:
    def __init__(self):
        self.model = None
        
    def initialize(self, model_name: str = "model_whisper", model_size: str = "base"):
        '''初始化并加载模型'''
        if not is_model_manager_available():
            logger.error("ModelManager 不可用")
            return False
            
        manager = get_model_manager()
        
        # 检查模型是否注册
        if not manager.is_registered(model_name):
            logger.error(f"模型 '{model_name}' 未注册")
            return False
        
        # 获取模型路径
        model_path = manager.get_model_path(model_name, size=model_size)
        if model_path is None or not model_path.exists():
            logger.error(f"模型文件不存在: {model_path}")
            return False
        
        # 加载模型（具体实现取决于模型类型）
        logger.info(f"正在加载模型: {model_path}")
        self.model = self._load_model(model_path)
        
        return True
    
    def _load_model(self, path):
        '''实际的模型加载逻辑'''
        # 根据模型类型实现
        pass
```

### 模型加载的最佳实践

1. **延迟加载**: 不要在模块导入时加载模型，而是在 `initialize()` 方法中加载
2. **错误处理**: 始终检查 ModelManager 是否可用和模型是否存在
3. **日志记录**: 记录模型加载过程，便于调试
4. **资源管理**: 在 `shutdown()` 方法中释放模型资源

```python
def shutdown(self):
    '''清理资源'''
    if self.model is not None:
        del self.model
        self.model = None
        logger.info("模型已卸载")
```
