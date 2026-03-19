# 错误码表

> **状态**: ✅ 已实现  
> **创建**: 2025/01  
> **更新**: 2026/03/19  
> **关联**: code_standards.md, core/pub/event/errors.py

---

## 1. 概述

系统使用统一的错误码标识错误类型。错误发生时通过 `FatalSubsystemErrorEvent` 发布，主控订阅后执行：
1. 日志记录（error_code + 错误信息）
2. 语音播报："系统错误，错误码 E1001" (本地 TTS)
3. 推送后端（通过 MQTT，供前端展示告警）

---

## 2. 错误码格式

```
E{category}{sequence}

E — 前缀
category — 1位分类码
sequence — 3位序号
```

| 分类码 | 分类 | 范围 | 说明 |
|--------|------|------|------|
| 1 | 依赖缺失 | E1001-E1099 | 第三方包未安装 |
| 2 | 硬件故障 | E2001-E2099 | 摄像头/麦克风/电机/LiDAR 等 |
| 3 | 配置错误 | E3001-E3099 | 配置文件缺失/格式错误/版本不兼容 |
| 4 | 模型错误 | E4001-E4099 | AI 模型加载失败/文件缺失 |
| 5 | 通信错误 | E5001-E5099 | MQTT/WebSocket/网络相关 |
| 6 | 子模块错误 | E6001-E6099 | 子模块初始化/运行时致命错误 |
| 7 | 系统错误 | E7001-E7099 | 内存不足/线程异常/文件系统 |

---

## 3. 依赖缺失 (E1xxx)

| 错误码 | 缺失包 | 影响模块 | pip 包名 |
|--------|--------|----------|----------|
| E1001 | opencv-python (cv2) | 视觉、手势、追踪 | opencv-python |
| E1002 | numpy | 多个模块 | numpy |
| E1003 | torch | YOLO、Whisper | torch |
| E1004 | mediapipe | 手势识别 | mediapipe |
| E1005 | openai-whisper | 语音识别 (Whisper) | openai-whisper |
| E1006 | librosa | 语音识别 (Whisper) | librosa |
| E1007 | scipy | 语音识别 (Whisper) | scipy |
| E1008 | opencc | 语音识别 (繁简转换) | opencc-python-reimplemented |
| E1009 | piper-tts | 语音合成 (Piper) | piper-tts |
| E1010 | dashscope | 阿里云 ASR/TTS/LLM | dashscope |
| E1011 | openai | OpenAI/兼容 LLM | openai |
| E1012 | pyaudio | 音频播放 | pyaudio |
| E1013 | pyserial | 串口通信 | pyserial |
| E1014 | rich | 日志格式化 | rich |
| E1015 | psutil | 性能监控 | psutil |
| E1016 | fastapi | 监控 API | fastapi |
| E1017 | uvicorn | 监控服务器 | uvicorn |
| E1018 | ultralytics | YOLO 检测 | ultralytics |
| E1019 | picamera2 | 树莓派摄像头 (仅Linux) | picamera2 |
| E1020 | pyalsaaudio | Linux 音频 (仅Linux) | pyalsaaudio |
| E1021 | paho-mqtt | MQTT 客户端 | paho-mqtt |
| E1022 | ollama | 本地 LLM | ollama |
| E1023 | websocket-client | WS 流传输 | websocket-client |
| E1024 | msgpack | 数据序列化 | msgpack |

---

## 4. 硬件故障 (E2xxx)

| 错误码 | 说明 | 影响 |
|--------|------|------|
| E2001 | 摄像头打开失败 | 视觉功能不可用 |
| E2002 | 摄像头读取帧失败 | 视觉功能中断 |
| E2003 | 麦克风打开失败 | 语音输入不可用 |
| E2004 | 扬声器打开失败 | 语音输出不可用 |
| E2005 | 电机驱动连接失败 | 运动控制不可用 |
| E2006 | 电机驱动通信超时 | 运动控制中断 |
| E2007 | LiDAR 连接失败 | 雷达功能不可用 |
| E2008 | LiDAR 数据异常 | 避障/建图受影响 |
| E2009 | 串口设备未找到 | 硬件通信不可用 |
| E2010 | 舵机响应超时 | 动作执行失败 |

---

## 5. 配置错误 (E3xxx)

| 错误码 | 说明 |
|--------|------|
| E3001 | 配置文件不存在 |
| E3002 | 配置文件 JSON 解析失败 |
| E3003 | 配置版本不兼容 |
| E3004 | 必填配置项缺失 |
| E3005 | 子模块注册信息无效 |

---

## 6. 模型错误 (E4xxx)

| 错误码 | 说明 |
|--------|------|
| E4001 | 模型文件不存在 |
| E4002 | 模型加载失败 (格式/版本不兼容) |
| E4003 | 模型推理失败 |
| E4004 | 模型内存不足 |
| E4005 | Ollama 服务未运行 |

---

## 7. 通信错误 (E5xxx)

| 错误码 | 说明 |
|--------|------|
| E5001 | MQTT Broker 连接失败 |
| E5002 | MQTT 认证失败 |
| E5003 | MQTT 发布超时 |
| E5004 | WebSocket 服务器连接失败 |
| E5005 | WebSocket 连接断开 |
| E5006 | 网络不可用 |

---

## 8. 子模块错误 (E6xxx)

| 错误码 | 说明 |
|--------|------|
| E6001 | 子模块初始化失败 |
| E6002 | 子模块运行时致命异常 |
| E6003 | 子模块重启失败 (超过最大重试次数) |
| E6004 | 子模块类加载失败 |

---

## 9. 系统错误 (E7xxx)

| 错误码 | 说明 |
|--------|------|
| E7001 | 内存不足 (可用内存 < 500MB) |
| E7002 | 磁盘空间不足 |
| E7003 | 线程池耗尽 |
| E7004 | EventBus 事件积压 |

---

## 10. 使用方式

### 10.1 子模块中报告错误

```python
class MyModule(SubModule):
    def initialize(self, **kwargs):
        if not _CV2_AVAILABLE:
            self.handle_error(
                ImportError("opencv-python 未安装，请执行 uv sync"),
                fatal=True,
                error_code="E1001"
            )
            return False
        # ...正常初始化
```

### 10.2 主控处理错误

```python
def _on_fatal_error(self, event: FatalSubsystemErrorEvent):
    # 1. 日志
    self.logger.critical(f"[{event.error_code}] {event.module}: {event.message}")
    
    # 2. 语音播报（如 TTS 可用）
    self._speak_error(event.error_code)
    
    # 3. 推送后端（如 MQTT 可用）
    self._push_error_to_backend(event)
    
    # 4. 尝试重启模块
    self._fatal_queue.put(event)
```

### 10.3 错误播报格式

```
TTS: "系统错误，错误码 E1001，视觉模块依赖缺失"
```
