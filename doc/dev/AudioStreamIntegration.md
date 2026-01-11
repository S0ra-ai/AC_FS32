# 音频流集成说明

## 问题分析

### 现状
监控工具显示 `audio_input` StreamChannel **没有订阅者**，原因是：

1. **唤醒词模块** (`wakeup_word`) - 使用自己的 PyAudio 流
2. **语音识别模块** (`voice_recognition`) - 尚未实现

### 设计意图

根据系统架构，音频流应该通过以下方式工作：

```
MainController (HAL)
    ↓ 音频采集
StreamChannel["audio_input"]
    ↓ 发布音频帧
    ├─→ WakeupWord.subscribe()  ← 订阅音频流
    └─→ VoiceRecognition.subscribe()  ← 订阅音频流
```

## 当前实现

### 唤醒词模块 (wakeup_word)

**当前方式**：
```python
# __init__.py line ~330
import pyaudio
self._stream = self._pyaudio.open(
    format=pyaudio.paInt16,
    channels=self._channels,
    rate=self._sample_rate,
    input=True,
    frames_per_buffer=self._chunk_size
)
# 直接从 PyAudio 读取
```

**问题**：
- ❌ 不使用 MainController 的 `audio_input` 通道
- ❌ 无法在监控工具中看到订阅关系
- ❌ 与其他模块无法共享同一音频流
- ❌ 资源重复占用（多个模块都打开音频设备）

## 解决方案

### 方案 A：修改唤醒词模块使用 StreamChannel（推荐）

**优点**：
- ✅ 符合系统架构设计
- ✅ 统一音频源管理
- ✅ 资源共享，减少设备占用
- ✅ 监控工具可见订阅关系

**实现步骤**：

1. **在 `initialize()` 中订阅流通道**：
```python
def initialize(self, **kwargs) -> None:
    self._load_config()
    self._setup_wakeup_pattern()
    # 不再需要 _setup_audio_system()
    self._init_states()
    self.subscribe_events()
    
    # 订阅音频流
    if self.streamChannel:
        self.streamChannel.subscribe(self._on_audio_frame)
    
    self._initialized = True
```

2. **实现音频帧回调**：
```python
def _on_audio_frame(self, audio_data: bytes) -> None:
    '''
    :brief 处理音频帧
    :param audio_data: 音频数据（bytes）
    '''
    if not self._running:
        return
    
    # 转换为 numpy array
    import numpy as np
    frame = np.frombuffer(audio_data, dtype=np.int16)
    
    # 处理检测逻辑（原 _detect_loop 中的逻辑）
    self._process_audio_frame(frame)
```

3. **移除 PyAudio 流管理**：
```python
def start(self) -> bool:
    if not self._enabled:
        return False
    
    self._running = True
    self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_LISTENING)
    
    # 通知主控启动音频输入
    from core.pub.event import AudioInputStreamControlEvent
    self.eventBus.publish(AudioInputStreamControlEvent(action="start"))
    
    return True

def stop(self) -> None:
    self._running = False
    self.stateStore.set(KEY_WAKEUP_STATE, STATE_WAKEUP_IDLE)
    
    # 可选：通知主控停止音频输入
    # （如果没有其他订阅者）
```

### 方案 B：保持当前实现（兼容性）

如果出于兼容性或独立性考虑保持当前实现：

**需要做的**：
1. 在文档中说明这是有意设计
2. 监控工具添加说明：某些模块可能使用独立音频流
3. 考虑未来迁移到 StreamChannel

## 语音识别模块集成

语音识别模块应该从一开始就使用 StreamChannel：

```python
class VoiceRecognition(SubModule):
    def initialize(self, **kwargs):
        # ... 初始化其他组件
        
        # 订阅音频流
        if self.streamChannel:
            self.streamChannel.subscribe(self._on_audio_data)
    
    def _on_audio_data(self, audio_data: bytes):
        '''处理音频数据进行识别'''
        if not self._is_recognizing:
            return
        
        # 添加到缓冲区
        self._audio_buffer.append(audio_data)
        
        # 达到足够长度时进行识别
        if len(self._audio_buffer) >= self._min_frames:
            self._perform_recognition()
```

## 主控音频流管理

MainController 已经实现了音频输入流管理：

```python
# MainController.py
def _audio_in_worker(self):
    '''音频采集工作线程'''
    channel = self.channels["audio_input"]
    mic = self.mic
    
    while self.running:
        if self.audio_in_enabled:
            if not mic._is_open:
                mic.open()
            
            data = mic.read()
            if data:
                channel.publish(data)  # ← 发布到 StreamChannel
```

## 监控效果

修改后，监控工具应该显示：

**流通道监控** → **audio_input**：
- 订阅者数: **2** (WakeupWord + VoiceRecognition)
- 缓冲占用: 1/10
- 状态: ✅ 运行中

## 迁移步骤

1. **第一阶段**：创建新的音频处理方法
   - 保留旧的 PyAudio 代码
   - 添加 StreamChannel 订阅代码
   - 通过配置选择使用哪种方式

2. **第二阶段**：测试验证
   - 确保新方式功能正常
   - 性能测试
   - 延迟测试

3. **第三阶段**：完全迁移
   - 移除 PyAudio 相关代码
   - 更新文档

## 注意事项

### 音频格式一致性

确保 MainController 的音频采集参数与模块期望一致：

```python
# MainController HAL
mic = AudioInput(
    device_id=mic_info['id'],
    rate=44100,  # ← 采样率
    channels=1,  # ← 声道数
    chunk=1024   # ← 缓冲大小
)

# 唤醒词模块期望
self._sample_rate = 16000  # ← 需要重采样？
self._channels = 1
self._chunk_size = 1024
```

如果参数不匹配，需要添加重采样逻辑。

### 性能考虑

- StreamChannel 默认 `maxsize=10`，可能需要调整
- 音频帧发布频率高，确保订阅者处理足够快
- 考虑使用环形缓冲区

## 参考

- [SubmoduleDevelopment.md](SubmoduleDevelopment.md) - 子模块开发规范
- [MainController.py](../../src/core/MainController.py) - 主控实现
- [StreamChannel.py](../../src/core/StreamChannel.py) - 流通道实现
