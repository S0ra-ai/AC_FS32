# TextToSpeech 模块

## 模块概述

文字转语音（TTS）模块，提供基于 Piper TTS 的离线语音合成功能。采用事件驱动架构，支持自动模型下载和管理。

## 功能特性

- 离线语音合成（基于 Piper TTS）
- 事件驱动的异步处理
- 自动模型下载和管理
- 支持多种语音参数配置（语速、音量、音调等）
- 状态监控和事件通知

## 模块架构

### 核心类

- `TextToSpeechController`: 主控制器，继承自 `SubModule` 基类

### 事件

- `TTSRequestEvent`: TTS 语音合成请求事件
- `TTSStateChangeEvent`: TTS 状态变化事件
- `TTSSpeakStartEvent`: TTS 开始说话事件
- `TTSSpeakEndEvent`: TTS 结束说话事件
- `TTSEngineConfigEvent`: TTS 引擎配置变更事件

### 状态键

- `text_to_speech.enabled`: TTS 模块启用状态
- `text_to_speech.engine`: 当前使用的 TTS 引擎
- `text_to_speech.rate`: TTS 语音速率
- `text_to_speech.volume`: TTS 语音音量
- `text_to_speech.model`: 当前使用的语音模型
- `text_to_speech.state`: TTS 模块运行状态
- `text_to_speech.is_speaking`: TTS 是否正在说话
- `text_to_speech.sample_rate`: 默认音频采样率
- `text_to_speech.channels`: 音频通道数
- `text_to_speech.chunk_size`: 音频块大小
- `text_to_speech.buffer_size`: 音频缓冲区大小
- `text_to_speech.language`: TTS 语言
- `text_to_speech.voice`: TTS 语音
- `text_to_speech.pitch`: TTS 音调
- `text_to_speech.speed`: TTS 语速

## 配置文件

配置文件位于 `config/text_to_speech.json`：

```json
{
  "_comment": "TTS模块配置文件",
  "TTS_ENABLED": true,
  "TTS_ENGINE": "piper",
  "TTS_RATE": 1.0,
  "TTS_VOLUME": 0.8,
  "TTS_MODEL": "zh_CN-huayan-medium",
  "TTS_SAMPLE_RATE": 22050,
  "TTS_CHANNELS": 1,
  "TTS_CHUNK_SIZE": 1024,
  "TTS_BUFFER_SIZE": 4096,
  "TTS_LANGUAGE": "zh-cn",
  "TTS_VOICE": "zh-CN-HuayanNeural",
  "TTS_PITCH": 0.0,
  "TTS_SPEED": 1.0
}
```

## 使用方法

### 发起语音合成请求

```python
from text_to_speech.events import TTSRequestEvent

# 发布 TTS 请求事件
eventBus.publish(TTSRequestEvent(
    text="你好，欢迎使用智能机器人系统",
    engine="piper",
    rate=1.0,
    volume=0.8,
    model="zh_CN-huayan-medium",
    priority=0
))
```

### 监听 TTS 状态变化

```python
from text_to_speech.events import TTSStateChangeEvent

def on_tts_state_change(event):
    print(f"TTS 状态变化: {event.old_state} -> {event.new_state}")

eventBus.subscribe(TTSStateChangeEvent, on_tts_state_change)
```

### 监听 TTS 说话事件

```python
from text_to_speech.events import TTSSpeakStartEvent, TTSSpeakEndEvent

def on_speak_start(event):
    print(f"开始说话: {event.text}")

def on_speak_end(event):
    print(f"说话结束: {event.text}, 成功: {event.success}")

eventBus.subscribe(TTSSpeakStartEvent, on_speak_start)
eventBus.subscribe(TTSSpeakEndEvent, on_speak_end)
```

## 模型管理

### 模型文件位置

模型文件默认位于 `src/model/model_piper/` 目录：

- `zh_CN-huayan-medium.onnx`: 模型文件
- `zh_CN-huayan-medium.onnx.json`: 模型配置文件

### 使用 ModelManager

模块使用 `ModelManager` 统一管理模型：

```python
from core.ModelManager import get_model_manager

model_manager = get_model_manager()
if model_manager and model_manager.is_registered("model_piper"):
    model_path = model_manager.get_model_path("model_piper", "zh_CN-huayan-medium", ".onnx")
    config_path = model_manager.get_model_path("model_piper", "zh_CN-huayan-medium", ".onnx.json")
```

## 依赖项

- `piper-tts`: Piper TTS 引擎
- `numpy`: 数值计算
- `sounddevice`: 音频播放（可选）
- `soundfile`: 音频文件读写（可选）

## 注意事项

1. 模型文件需要手动下载到指定目录
2. 模块使用 `ModelManager` 管理模型，不再支持自动下载
3. 音频输出通过 `StreamChannel` 的 `audio_output` 通道发布
4. 模块采用异步处理，避免阻塞主线程

## 版本历史

### 1.0.0 (2026/01/09)
- 初始版本
- 实现基本的 TTS 功能
- 支持 Piper TTS 引擎
- 采用事件驱动架构
