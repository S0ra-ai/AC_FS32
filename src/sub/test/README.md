### README

测试脚本目录 — 模拟主控调用子模块进行原理验证

#### 脚本列表

| 脚本 | 说明 | 平台 |
|------|------|------|
| `test_dog_movement_tts.py` | 小狗舵机运动 + TTS 语音综合测试 | 小狗 |
| `test_chassis_actions.py` | 底盘动作验证（前进/后退/转弯/制动） | 小车 |
| `test_controller.py` | 底盘控制器初始化与事件测试 | 通用 |
| `test_tts.py` | TTS 引擎测试（Piper/Aliyun） | 通用 |
| `test_voice_recognition.py` | 语音识别（Whisper）测试 | 通用 |
| `test_wakeup.py` | 唤醒词检测测试 | 通用 |
| `test_wakeup_voice_integration.py` | 唤醒 + 语音识别联合测试 | 通用 |
| `test_camera_integration.py` | 摄像头 + 视觉避障测试 | 通用 |
| `test_peripherals.py` | 外设测试（蜂鸣器/LED/RGB/OLED/IMU） | 通用 |
| `download_whisper_model.py` | 下载 Whisper 模型（工具脚本） | 通用 |
