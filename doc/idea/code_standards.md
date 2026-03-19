# 代码规范与质量标准

> **状态**: 生效  
> **创建**: 2025/01  
> **适用**: 所有 src/ 下的 Python 代码

---

## 1. 依赖管理

### 1.1 依赖声明原则

- `pyproject.toml` 是唯一依赖源，禁止散落的 `requirements.txt`
- 核心依赖（必须安装）放在 `[project].dependencies`
- 平台相关依赖通过 `[project.optional-dependencies]` 分组：
  - `linux`: Linux/RPi 专用（picamera2, pyalsaaudio）
  - `dev`: 开发工具（pytest, ruff 等）

### 1.2 缺失依赖处理

**禁止 raise ImportError 中断程序。** 使用事件系统报告错误：

```python
# 模块级：try/except 设置可用标志
try:
    import cv2
    _CV2_AVAILABLE = True
except ImportError:
    _CV2_AVAILABLE = False

class MyModule(SubModule):
    def initialize(self, **kwargs):
        # initialize() 中检查依赖，缺失则发布致命错误事件
        if not _CV2_AVAILABLE:
            self.handle_error(
                ImportError("opencv-python 未安装，请执行 uv sync"),
                fatal=True,
                error_code="E1001"
            )
            return False
        # ...正常初始化
```

**内部项目模块**（core 下的模块）直接导入，不做 try/except：

```python
# ✅ 内部模块直接导入
from .ConfigManager import ConfigManager
from .EventBus import EventBus
```

**错误码**: 每个缺失依赖有唯一错误码，详见 `doc/idea/error_codes.md`

---

## 2. 注释风格规范

### 2.1 文件头

每个 `.py` 文件必须包含标准头部：

```python
'''
:brief 一句话描述模块功能
:desc 详细说明（可选，复杂模块必填）

:author 作者名
:date YYYY/MM/DD
:version X.Y.Z
:history
    X.Y.Z - YYYY/MM/DD
        :brief 变更说明
'''
```

- `:author` 填真实姓名或 GitHub ID，不写 "AI"、"AI Assistant"
- `:history` 条目使用 `:brief` 标签，不使用 `:details`

### 2.2 类/函数文档

```python
class MyClass:
    '''
    :brief 一句话描述
    :desc 详细说明（可选）
    '''

def my_function(param1: int, param2: str) -> bool:
    '''
    :brief 功能简述
    :param param1: 参数说明
    :param param2: 参数说明
    :return 返回值说明
    :raises ValueError: 异常说明
    '''
```

### 2.3 行内注释

- 只注释**不显而易见**的逻辑，不复述代码
- 禁止推测性注释（"这里可以添加..."、"未来可能需要..."）
- 使用 `[Category]` 前缀标记关键操作：`# [Motor] 发送PWM指令`

### 2.4 禁止的注释模式

```python
# ❌ 复述代码
x = 0  # 将 x 设为 0

# ❌ AI 味注释
# Initialize the variable to store the result
result = None

# ❌ 过度解释
# 使用 for 循环遍历列表中的每一个元素
for item in items:
    ...

# ❌ 推测性注释
# 可以在此处添加对 value 类型的检查（如果需要严格限制）
```

---

## 3. Git 提交规范

### 3.1 每次功能完成必须

1. 在功能分支 (`feature/*`) 上开发
2. 提交信息遵循 Conventional Commits
3. 合并到 `develop` 后更新 `CHANGELOG`
4. 涉及新功能规范时更新 `doc/idea/` 下对应文档

### 3.2 提交信息格式

```
<type>(<scope>): <description>

[optional body]

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```

类型：feat / fix / docs / refactor / chore / build / test

---

## 4. 代码质量

### 4.1 错误处理

- **禁止 `raise` 跨模块边界** — 子模块中的错误通过事件系统报告
- 致命错误：`self.handle_error(error, fatal=True, error_code="Exxxx")` → 发布 `FatalSubsystemErrorEvent`
- 普通错误：`self.handle_error(error, fatal=False, error_code="Exxxx")` → 日志记录
- 主控订阅错误事件后：TTS 播报错误码 + MQTT 推送后端
- 错误码表：`doc/idea/error_codes.md`
- 禁止裸 `except:`，必须指定异常类型
- 工具类（无 handle_error）使用 `logger.error()` + 返回默认值

```python
# ✅ 正确：事件驱动错误报告
def initialize(self, **kwargs):
    if not _CV2_AVAILABLE:
        self.handle_error(
            ImportError("cv2 未安装"),
            fatal=True, error_code="E1001"
        )
        return False

# ❌ 错误：raise 跨模块
def initialize(self, **kwargs):
    if not _CV2_AVAILABLE:
        raise ImportError("cv2 未安装")  # 禁止！
```

### 4.2 事件驱动四大组件使用规范

#### EventBus — 模块间通信

- 子模块间**禁止直接方法调用**，必须通过事件通信
- 导入其他模块的 `events.py` / `states.py` 是允许的
- 事件处理器中禁止耗时操作（阻塞总线），应转发到工作线程

```python
# ✅ 正确：通过事件通信
self.eventBus.publish(TTSRequestEvent(text="你好"))

# ❌ 错误：直接调用另一个子模块的方法
tts_module = get_module("text_to_speech")
tts_module.speak("你好")
```

#### StateStore — 共享状态

- 其他模块可能读取的状态**必须**同步到 StateStore
- 仅存放轻量数据：数值、字符串、布尔值
- **禁止**存放 numpy 数组、图像、音频等重型数据
- 状态键格式：`module.feature.property`（snake_case）
- 在 `states.py` 中定义常量

```python
# ✅ 正确：pose 同步到 StateStore（其他模块可读）
self._pose_x = new_x  # 内部快速访问
self.stateStore.set("nav.pose_x", new_x)  # 跨模块可见

# ❌ 错误：仅存为实例变量
self._pose_x = new_x  # 其他模块无法访问
```

#### DataBuffer — 重型数据传递

- 图像、音频、点云等**必须**通过 DataBuffer 传递
- 每次 `put()` 前检查并 `release()` 旧数据
- `shutdown()` 中必须 `release()` 所有持有的数据
- 禁止将 numpy 数组存为实例变量长期持有

```python
# ✅ 正确：通过 DataBuffer 传递帧
if self.dataBuffer.exists(self._frame_id):
    self.dataBuffer.release(self._frame_id)
self.dataBuffer.put(self._frame_id, frame, metadata={"source": self.module_name})

# ❌ 错误：实例变量存储帧
self._latest_frame = frame  # 内存泄漏风险
```

#### StreamChannel — 实时流

- 仅用于实时流式数据（视频帧、音频流）
- 回调中处理完数据后**不要持久化**到实例变量
- 子模块通过 `self.get_hal_device()` 获取 HAL 设备订阅流

### 4.3 工具类放置规范

- 通用算法工具（PID、颜色检测等）放 `core/utils/`
- 子模块专属工具放在子模块内部
- **禁止**从一个子模块直接导入另一个子模块的非 events/states 文件

### 4.4 线程安全

- 共享状态使用 `threading.Lock` 或 `threading.Event`
- 禁止裸 `bool` 标志跨线程通信
- EventBus handler 中不做耗时操作

### 4.5 资源管理

- DataBuffer 数据必须显式 `release()`
- 硬件设备必须在 `shutdown()` 中关闭
- 线程必须在 `shutdown()` 中 join
- 硬件访问**必须**通过 HAL 抽象层 (`self.get_hal_device()`)
