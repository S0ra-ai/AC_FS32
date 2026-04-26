# AC_FS32 配置参考手册

> **版本**: v1.26.0
> **更新**: 2026/03/23
> 本文档详细说明 `config/` 目录下所有配置文件的字段含义和使用方法。

---

## 目录

- [通用说明](#通用说明)
- [system.json — 系统级配置](#systemjson--系统级配置)
- [submodules.json — 子模块注册与启用](#submodulesjson--子模块注册与启用)
- [runtime_profiles.json — 运行 Profile 配置](#runtime_profilesjson--运行-profile-配置)
- [hal.json — 硬件抽象层配置](#haljson--硬件抽象层配置)
- [controller.json — 底盘控制器配置](#controllerjson--底盘控制器配置)
- [voice_recognition.json — 语音识别配置](#voice_recognitionjson--语音识别配置)
- [wakeup_word.json — 唤醒词检测配置](#wakeup_wordjson--唤醒词检测配置)
- [text_to_speech.json — 语音合成配置](#text_to_speechjson--语音合成配置)
- [interaction_manager.json — 交互管理器配置](#interaction_managerjson--交互管理器配置)
- [person_follower.json — 人员跟随配置](#person_followerjson--人员跟随配置)
- [perception_fusion.json — 感知融合配置](#perception_fusionjson--感知融合配置)
- [object_tracking.json — 颜色追踪配置](#object_trackingjson--颜色追踪配置)
- [line_following.json — 巡线配置](#line_followingjson--巡线配置)
- [yolo_detector.json — YOLO 目标检测配置](#yolo_detectorjson--yolo-目标检测配置)
- [hand_gesture.json — 手势识别配置](#hand_gesturejson--手势识别配置)
- [lidar_controller.json — LiDAR 控制器配置](#lidar_controllerjson--lidar-控制器配置)
- [calibration.json — 校准工具配置](#calibrationjson--校准工具配置)
- [models.json — 模型管理配置](#modelsjson--模型管理配置)
- [action_registry.json — 共享动作目录](#action_registryjson--共享动作目录)
- [llm_agent.json — LLM Agent 配置](#llm_agentjson--llm-agent-配置v20-升级)
- [prompts/robot_assistant.md — 系统提示词](#promptsrobot_assistantmd--系统提示词)
- [slam.json — SLAM 建图配置](#slamjson--slam-建图配置)
- [autonomous_exploration.json — 自主探索配置](#autonomous_explorationjson--自主探索配置)
- [localization_fusion.json — 定位融合配置](#localization_fusionjson--定位融合配置)
- [navigation.json — 自主导航配置](#navigationjson--自主导航配置)
- [llm_service.json — LLM 接口管理配置](#llm_servicejson--llm-接口管理配置)
- [simulation_runtime.json — 后端仿真接管配置](#simulation_runtimejson--后端仿真接管配置)
- [teleop.json — 遥控控制配置](#teleopjson--遥控控制配置)
- [cloud_api.json — 云端 API 配置](#cloud_apijson--云端-api-配置)
- [fall_detection.json — 跌倒检测配置](#fall_detectionjson--跌倒检测配置)
- [mqtt_client.json — MQTT 客户端配置](#mqtt_clientjson--mqtt-客户端配置)
- [nano_tracker.json — NanoTrack 目标追踪配置](#nano_trackerjson--nanotrack-目标追踪配置)
- [qr_detector.json — QR 码检测配置](#qr_detectorjson--qr-码检测配置)
- [servo_deviation.json — 舵机偏差数据](#servo_deviationjson--舵机偏差数据)
- [workflows.json — 工作流定义配置](#workflowsjson--工作流定义配置)
- [ws_streamer.json — WebSocket 流配置](#ws_streamerjson--websocket-流配置)

---

## 通用说明

- 所有配置文件为 JSON 格式，存放在 `config/` 目录
- 每个文件包含 `_meta` 字段记录版本信息
- `_comment` 开头的字段为注释，不影响运行
- ConfigManager 加载配置时支持缓存和版本迁移

---

## system.json — 系统级配置

系统全局配置，包括平台类型、监控服务和日志设置。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `platform.type` | int | `0` | 平台类型：`0`=测试（Windows），`1`=小车（Ackermann） |
| `debug.enabled` | bool | `false` | 持久调试模式：自动启用 Monitor 等调试功能（由 `.env` `AC_FS32_DEBUG` 在 `--init` 时写入） |
| `monitor.enabled` | bool | `false` | 是否启用 MonitorAPI 监控服务（debug 模式下自动覆盖为 `true`） |
| `monitor.host` | string | `"0.0.0.0"` | 监控服务监听地址，`"0.0.0.0"` 局域网可访问，`"127.0.0.1"` 仅本机 |
| `monitor.port` | int | `9090` | 监控服务端口 |
| `monitor.update_interval` | float | `0.5` | 数据推送间隔（秒），建议 0.5-2 |
| `logging.default_level` | string | `"INFO"` | 默认日志级别：`DEBUG`/`INFO`/`WARNING`/`ERROR` |
| `logging.log_dir` | string | `"logs"` | 日志文件目录 |
| `hardware.auto_detect` | bool | `true` | 是否自动检测硬件设备 |
| `hardware.camera_enabled` | bool | `true` | 是否启用摄像头 |
| `hardware.microphone_enabled` | bool | `true` | 是否启用麦克风 |
| `hardware.speaker_enabled` | bool | `true` | 是否启用扬声器 |

> **注意**：环境变量 `AC_FS32_PLATFORM` 优先于 `platform.type` 配置。可选值：`test`、`car`。历史 `dog` 平台代码已迁入 `bak/puppy/ac_fs32/`。

### 监控服务使用指南

启用后通过浏览器访问 `http://<设备IP>:9090`，功能包括：

**REST API**

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/status` | 系统状态概览（CPU、内存、运行时间） |
| GET | `/api/states` | 所有 StateStore 键值 |
| GET | `/api/events` | 最近事件历史记录 |
| GET | `/api/subscribers` | 事件订阅关系 |
| GET | `/api/databuffer` | DataBuffer 数据缓冲状态 |
| GET | `/api/streams` | StreamChannel 通道状态 |
| GET | `/api/performance` | 性能计数器 |
| GET | `/api/modules` | 已加载子模块及运行状态 |
| GET | `/api/event_types` | 所有 Event 子类及字段定义（用于动态表单） |
| GET | `/api/hal` | HAL 硬件设备状态 |
| POST | `/api/event` | 发布事件（JSON body 含 `type` 和 `data`） |
| POST | `/api/module/start/{name}` | 启动子模块 |
| POST | `/api/module/stop/{name}` | 停止子模块 |
| POST | `/api/module/reload/{name}` | 热重载子模块 |

**WebSocket**

- 连接 `ws://<设备IP>:9090/ws`
- 自动推送：`system_data`（周期性）+ 每个事件触发的实时推送
- 事件数据包含触发的 handlers 信息

**前端界面**

6 个页面：仪表盘（Dashboard）、事件流（Events）、状态（States）、模块（Modules）、控制（Control）、硬件（Hardware）。

---

## submodules.json — 子模块注册与启用

管理所有子模块的加载顺序和启用状态。

### 顶层字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `enabled_modules` | string[] | 启用的模块列表（按加载顺序排列） |
| `modules` | object | 各模块的详细配置 |

### 模块配置字段

每个模块条目的通用字段：

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | — | 是否启用此模块 |
| `auto_start` | bool | `false` | 初始化后是否自动调用 `start()` |
| `class_name` | string | — | 模块主类名（用于动态导入） |
| `config_file` | string | — | 模块配置文件名 |
| `comment` | string | — | 模块说明 |

### 已注册模块列表

| 模块名 | 类名 | 说明 |
|--------|------|------|
| `logger` | — | 日志模块（最先初始化） |
| `voice_recognition` | `VoiceRecognition` | 语音识别 |
| `wakeup_word` | `WakeupController` | 唤醒词检测 |
| `text_to_speech` | `TextToSpeechController` | 语音合成 |
| `controller` | `ChassisController` | 底盘控制器 |
| `simulation_runtime` | `SimulationRuntime` | 后端仿真运行时 / effective platform 接管 |
| `object_tracking` | `ObjectTracker` | 颜色追踪 |
| `line_following` | `LineFollower` | 巡线 |
| `yolo_detector` | `YoloDetector` | YOLOv5 目标检测 |
| `hand_gesture` | `HandGestureRecognizer` | 手势识别 |
| `lidar_controller` | `LidarController` | LiDAR 控制器 |
| `slam` | `SlamModule` | SLAM 建图 |
| `autonomous_exploration` | `AutonomousExploration` | 前沿自主探索，生成导航目标，完成后返航并触发地图保存 |
| `localization_fusion` | `LocalizationFusion` | 融合命令里程计、IMU 和 LiDAR 扫描质量，输出导航定位门禁 |
| `navigation` | `NavigationModule` | 自主导航 |
| `llm_service` | `LLMService` | LLM 接口管理 |
| `llm_agent` | `LLMAgent` | LLM 对话 Agent |
| `interaction_manager` | `InteractionManager` | 交互管理器 |
| `perception_fusion` | `PerceptionFusion` | 多传感器感知融合 |
| `calibration` | `CalibrationModule` | 校准工具 |
| `teleop` | `TeleopController` | 手柄/遥控控制 |
| `person_follower` | `PersonFollower` | 人员跟随 |
| `mqtt_client` | `MqttClientModule` | MQTT 通信客户端 |
| `ws_streamer` | `WsStreamerModule` | WebSocket 流传输 |
| `nano_tracker` | `NanoTracker` | NanoTrack 目标追踪 |
| `fall_detection` | `FallDetector` | 跌倒检测 |
| `qr_detector` | `QRDetector` | QR 码检测 |

### 启动模式分类

| 模式 | 模块 | 说明 |
|------|------|------|
| `auto_start: true` | logger, event_runtime, telemetry_bridge, localization_fusion, wakeup_word, text_to_speech, controller, simulation_runtime, teleop, llm_service, semantic_planner, plan_executor, interaction_manager, mqtt_client, ws_streamer, perception_fusion | 服务型/常驻型，初始化后自动启动 |
| `auto_start: false` | voice_recognition, object_tracking, line_following, yolo_detector, hand_gesture, lidar_controller, slam, navigation, llm_agent, person_follower, nano_tracker, fall_detection, qr_detector, calibration | 事件触发型，初始化并订阅事件，收到特定事件后启动 |

> **effective platform 语义**：`system.platform` / `system.effective_platform` 表示当前业务层应按哪个平台运行；硬件真实平台保留在 `system.physical_platform`，主要用于 HAL 初始化和诊断。进入仿真后，`simulation_runtime` 会把 effective platform 切到所选 `car` / `test`。

---

## runtime_profiles.json — 运行 Profile 配置

运行 Profile 在加载 `submodules.json` 后按部署场景覆盖启用模块，不改写原始配置。选择优先级：环境变量 `AC_FS32_PROFILE` > `system.json` 的 `runtime.profile` > `runtime_profiles.json.default_profile`。

| Profile | 说明 |
|---------|------|
| `minimal_car` | 车端最小安全运行：日志、事件治理、底盘、定位、遥控、MQTT |
| `dev_car` | 开发车端：使用 `submodules.json` 的默认模块集合 |
| `simulation_dev` | 开发机仿真：启用仿真接管、语义规划和 Monitor 调试 |
| `full_ai_car` | 完整 AI 车端：启用语音、LLM、视觉、语义计划、探索和云通信 |

| 字段 | 类型 | 说明 |
|------|------|------|
| `default_profile` | string | 未显式指定时使用的 Profile |
| `profiles.*.enabled_modules` | string[] | 覆盖启用模块列表；为 `null` 时沿用 `submodules.json` |
| `profiles.*.extra_modules` | string[] | 在当前启用列表基础上追加模块 |
| `profiles.*.disable_modules` | string[] | 从启用列表移除并标记 disabled |
| `profiles.*.module_overrides` | object | 对 `modules.<name>` 条目进行浅合并覆盖 |

---

## hal.json — 硬件抽象层配置

HAL 设备的默认配置参数。

### audio — 音频

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `sample_rate` | int | `44100` | 输入采样率 (Hz) |
| `output_sample_rate` | int | — | 输出采样率 (Hz)，未设置时使用 `sample_rate`。TTS (Piper) 需要 `22050` |
| `channels` | int | `1` | 声道数 |
| `chunk_size` | int | `1024` | 每次读取的采样数 |
| `format` | string | `"int16"` | 采样格式 |
| `input_device` | string | `"default"` | ALSA 输入设备名 |
| `output_device` | string | `"default"` | ALSA 输出设备名 |

> **提示**：使用 `aplay -l` 查看可用输出设备。若系统运行 PipeWire/PulseAudio，`"default"` 会自动路由到正确设备。
> 也可指定 ALSA 硬件设备（如 `"plughw:2,0"`）绕过音频服务器直接访问。

### video — 视频

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `device` | string | `"/dev/video0"` | 摄像头设备路径 |
| `width` | int | `640` | 图像宽度 |
| `height` | int | `480` | 图像高度 |
| `fps` | int | `30` | 帧率 |
| `pixel_format` | string | `"yuyv"` | 像素格式 |

### motor — 电机控制器

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `device` | string | `"/dev/rrc"` | STM32 串口设备路径 |
| `baudrate` | int | `1000000` | 波特率 |
| `timeout` | float | `0.5` | 串口超时（秒） |

> **历史说明**：旧版小狗平台串口探测与四足配置已迁入 `bak/puppy/ac_fs32/`，当前活跃系统不再加载 `controller_quadruped.json`。
> 系统会自动尝试 `/dev/ttyUSB0`、`/dev/ttyUSB1`、`/dev/ttyUSB2`。适用于开发阶段 USB 串口接口不固定的场景。

### lidar — LiDAR

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用 LiDAR |
| `type` | string | `"MS200"` | 型号：`MS200`/`LD19`/`A1`/`G4` |
| `device` | string | `"/dev/ldlidar"` | 设备路径（udev 规则映射） |
| `baudrate` | int | `230400` | 波特率 |
| `scan_frequency` | int | `10` | 扫描频率 (Hz) |
| `angle_min` | float | `0.0` | 最小扫描角度 (°) |
| `angle_max` | float | `360.0` | 最大扫描角度 (°) |
| `range_min` | float | `0.05` | 最小测量距离 (m) |
| `range_max` | float | `12.0` | 最大测量距离 (m) |

### mounts — 传感器安装位置

传感器相对于 `base_link` 的物理安装位置（单位：米，来自 URDF）。

| 传感器 | x | y | z | 说明 |
|--------|---|---|---|------|
| camera | 0.064015 | -0.00013463 | 0.051155 | 摄像头位置 |
| lidar | -0.0096019 | -0.00008533 | 0.092501 | LiDAR 位置 |

---

## controller.json — 底盘控制器配置

Ackermann 底盘运动学和电机控制参数。

### 顶层

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `kinematics_type` | string | `"ackermann"` | 运动学类型 |
| `chassis_type` | string | `"ackermann"` | 底盘类型 |

### geometry — 底盘几何参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `wheelbase` | float | `0.145` | 轴距 (m) |
| `track_width` | float | `0.133` | 轮距 (m) |
| `wheel_diameter` | float | `0.067` | 车轮直径 (m) |

### limits — 运动限制

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_linear_speed` | float | `0.6` | 最大线速度 (m/s) |
| `max_angular_speed` | float | `1.0` | 最大角速度 (rad/s) |
| `max_steering_angle` | float | `29.0` | 最大转向角 (°) |
| `max_acceleration` | float | `0.5` | 最大加速度 (m/s²) |

### motor — 电机参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `port` | string | `"/dev/ttyAMA0"` | 电机串口 |
| `baudrate` | int | `1000000` | 波特率 |
| `left_front_id` | int | `1` | 左前电机 ID |
| `right_front_id` | int | `2` | 右前电机 ID |
| `left_rear_id` | int | `3` | 左后电机 ID |
| `right_rear_id` | int | `4` | 右后电机 ID |
| `speed_factor` | float | `1.0` | 速度比例因子 |
| `encoder_resolution` | int | `1320` | 编码器分辨率 |
| `gear_ratio` | float | `1.0` | 齿轮比 |

### servo — 转向舵机

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `steering_id` | int | `1` | 转向舵机 ID |
| `steering_center` | int | `1500` | 中位脉宽 (μs) |
| `steering_range` | int | `500` | 转向范围 (μs) |
| `steering_direction` | int | `1` | 转向方向（1 或 -1） |

### pid — PID 参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `kp` | float | `1.0` | 比例系数 |
| `ki` | float | `0.0` | 积分系数 |
| `kd` | float | `0.0` | 微分系数 |

### safety — 安全参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `watchdog_timeout` | float | `0.5` | 看门狗超时（秒），超时无指令则停车 |
| `emergency_deceleration` | float | `2.0` | 紧急制动减速度 (m/s²) |

### odometry — 里程计

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用里程计 |
| `update_rate` | int | `20` | 更新频率 (Hz) |
| `linear_correction_factor` | float | `1.0` | 线速度校正系数 |
| `angular_correction_factor` | float | `1.0` | 角速度校正系数 |

---

## controller_quadruped.json

历史四足机器人（小狗平台）底盘控制器配置。活跃系统已不再加载，文件已迁入 `bak/puppy/ac_fs32/config/controller_quadruped.json`。

当前文档不再展开该配置字段，避免与小车主线混淆；如需追溯历史四足参数，请直接查看归档配置文件。

---

## voice_recognition.json — 语音识别配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `provider` | string | `"whisper"` | 识别引擎：`whisper`（离线）或 `aliyun`（在线） |
| `model_name` | string | `"base"` | 模型名称 |
| `model_size` | string | `"base"` | 模型大小：`tiny`/`base`/`small`/`medium`/`large` |
| `device` | string | `"cuda"` | 推理设备：`cuda`（GPU）或 `cpu` |
| `language` | string | `"zh"` | 识别语言：`zh`/`en`/`auto` |
| `sample_rate` | int | `16000` | 采样率 (Hz) |
| `channels` | int | `1` | 声道数 |
| `transcription_interval` | float | `3.0` | 转录间隔（秒） |
| `audio_enhancement_enabled` | bool | `true` | 音频增强 |
| `vad_enabled` | bool | `true` | 语音活动检测 (VAD) |
| `recognize_timeout` | float | `5.0` | 识别总超时（秒），超时无语音发出 NoSpeechEvent |
| `silence_timeout` | float | `2.0` | 静音超时（秒），判定说完发出 CompletedEvent |
| `min_audio_length` | float | `1.0` | 最短音频长度（秒） |
| `max_audio_length` | float | `30.0` | 最长音频长度（秒） |

---

## wakeup_word.json — 唤醒词检测配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `wakeup_method` | string | `"software"` | 唤醒方式：`software`（软件 VAD）或 `wonderecho`（WonderEcho Pro 硬件） |
| `wonderecho_port` | string | `"/dev/wonderecho"` | WonderEcho Pro 串口路径 |
| `wonderecho_baudrate` | int | `115200` | WonderEcho Pro 波特率 |
| `wakeup_word` | string[] | `["小车"]` | 唤醒词列表 |
| `enabled` | bool | `true` | 是否启用 |
| `threshold` | int | `500` | 唤醒阈值 |
| `sensitivity` | int | `20` | 灵敏度（1-100），越高越易触发，建议 15-25 |
| `sample_rate` | int | `16000` | 采样率 (Hz) |
| `channels` | int | `1` | 声道数 |
| `chunk_size` | int | `1024` | 每次读取的采样数 |
| `vad_energy_threshold` | int | `50` | VAD 能量阈值 |
| `vad_silence_threshold` | int | `2` | VAD 静音帧数阈值 |
| `vad_speech_threshold` | int | `1` | VAD 语音帧数阈值 |
| `speech_timeout` | float | `2.0` | 语音超时（秒） |
| `noise_frames_needed` | int | `30` | 噪声估计所需帧数 |
| `min_syllables` | int | `1` | 最少音节数 |
| `max_syllables` | int | `4` | 最多音节数 |
| `min_duration` | float | `0.1` | 最短语音时长（秒） |
| `max_duration` | float | `2.5` | 最长语音时长（秒） |
| `min_energy` | int | `50` | 最小能量 |
| `max_energy` | int | `20000` | 最大能量 |
| `confirmation_needed` | int | `1` | 唤醒确认次数 |
| `cooldown` | float | `1.0` | 冷却时间（秒），防止重复触发 |

---

## text_to_speech.json — 语音合成配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用 |
| `engine` | string | `"piper"` | TTS 引擎：`piper`（离线）或 `aliyun`（在线） |
| `rate` | float | `1.0` | 语速倍率 |
| `volume` | float | `0.8` | 音量（0.0-1.0） |
| `model` | string | `"zh_CN-huayan-medium"` | Piper 模型名称 |
| `sample_rate` | int | `22050` | 采样率 (Hz) |
| `channels` | int | `1` | 声道数 |
| `chunk_size` | int | `1024` | 每次写入的采样数 |
| `buffer_size` | int | `4096` | 缓冲区大小 |
| `language` | string | `"zh-cn"` | 语言 |
| `voice` | string | `"zh_CN-huayan-medium"` | 语音名称 |
| `pitch` | float | `0.0` | 音调偏移 |
| `speed` | float | `1.0` | 语速 |

---

## interaction_manager.json — 交互管理器配置

编排唤醒→识别→LLM→TTS 语音交互流水线，并提供通用语音确认能力。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `false` | 是否启用 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `multi_turn_enabled` | bool | `true` | 启用多轮对话 |
| `multi_turn_timeout` | float | `15.0` | 多轮对话超时（秒） |
| `wakeup_prompt` | string | `"我在听"` | 唤醒后回复语 |
| `timeout_prompt` | string | `"没有听到你说话"` | 超时回复语 |
| `error_prompt` | string | `"出了点问题，请再试一次"` | 错误回复语 |
| `goodbye_prompt` | string | `"好的，有需要再叫我"` | 结束回复语 |
| `include_vision` | bool | `false` | 对话时是否包含视觉信息（多模态） |
| `confirm_timeout` | float | `10.0` | 语音确认等待超时（秒） |
| `confirm_positive_keywords` | string[] | 见下方 | 确认对话中的肯定关键词列表 |
| `confirm_negative_keywords` | string[] | 见下方 | 确认对话中的否定关键词列表 |

### 语音确认关键词

肯定关键词（默认）：`是`、`好`、`好的`、`对`、`嗯`、`可以`、`行`、`没问题`、`确认`、`跟随`、`开始`、`继续`

否定关键词（默认）：`不`、`不要`、`不是`、`算了`、`取消`、`停`、`别`、`不用`、`不了`、`停止`

> **匹配规则**：否定词优先检查，避免"好的不要"被误判为肯定。都不匹配时默认否定。

---

## person_follower.json — 人员跟随配置

需要 YOLO 检测 + LiDAR + 底盘控制模块协同工作。通过语音确认关键决策点。

### 跟随参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `follow_distance` | float | `1.0` | 目标跟随距离 (m) |
| `distance_tolerance` | float | `0.3` | 距离容差 (m) |
| `max_speed` | float | `0.3` | 最大跟随速度 (m/s) |
| `min_speed` | float | `0.05` | 最小跟随速度 (m/s) |
| `lost_timeout` | float | `5.0` | 目标丢失超时（秒） |
| `search_timeout` | float | `30.0` | 搜索超时（秒） |
| `search_rotation_speed` | float | `0.3` | 搜索时旋转速度 (rad/s) |
| `obstacle_distance` | float | `0.4` | 障碍物安全距离 (m) |
| `camera_fov` | float | `60.0` | 摄像头视场角 (°) |
| `person_height_ref` | float | `1.7` | 参考人体高度 (m) |
| `confirm_timeout` | float | `10.0` | 语音确认等待超时（秒） |
| `pid.linear` | object | `{kp:0.5, ki:0, kd:0.1}` | 线速度 PID 参数 |
| `pid.angular` | object | `{kp:1.5, ki:0, kd:0.2}` | 角速度 PID 参数 |

### 语音反馈文本 (`tts_feedback`)

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `searching` | `"好的，我来找你"` | 开始搜索目标时播报 |
| `found` | `"已锁定目标，开始跟随"` | 锁定目标时播报（无确认模式） |
| `lost` | `"目标丢失了，正在搜索"` | 目标丢失时播报 |
| `timeout` | `"找不到跟随目标，已停止"` | 搜索超时时播报 |
| `stopped` | `"好的，已停止跟随"` | 用户指令停止时播报 |
| `confirm_prompt` | `"我看到前方有一个人，要跟随吗？"` | 检测到人后请求确认 |
| `confirm_accepted` | `"好的，开始跟随"` | 用户确认跟随 |
| `confirm_rejected` | `"好的，已取消"` | 用户拒绝跟随 |
| `confirm_timeout` | `"没有收到确认，已取消"` | 确认超时 |
| `lost_confirm_prompt` | `"找不到目标了，要继续搜索吗？"` | 丢失超时后询问 |
| `lost_confirm_accepted` | `"好的，继续搜索"` | 用户确认继续搜索 |
| `reacquired` | `"重新找到目标，继续跟随"` | 目标重新捕获 |

---

## perception_fusion.json — 感知融合配置

多传感器数据融合（视觉 + LiDAR）。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `fusion_rate` | int | `10` | 融合频率 (Hz) |
| `max_object_age` | float | `2.0` | 目标最大存活时间（秒） |
| `match_distance_threshold` | float | `0.5` | 匹配距离阈值 (m) |
| `camera.fov_horizontal` | float | `62.0` | 摄像头水平视场角 (°) |
| `camera.image_width` | int | `640` | 图像宽度 |
| `camera.image_height` | int | `480` | 图像高度 |
| `camera.focal_length_px` | float | `500.0` | 焦距（像素） |
| `camera.mount_position` | object | — | 摄像头安装位置（相对 base_link） |
| `lidar.mount_position` | object | — | LiDAR 安装位置（相对 base_link） |
| `lidar.range_min` | float | `0.05` | 最小测量距离 (m) |
| `lidar.range_max` | float | `12.0` | 最大测量距离 (m) |
| `kalman.process_noise` | float | `0.1` | 卡尔曼滤波过程噪声 |
| `kalman.measurement_noise` | float | `0.3` | 卡尔曼滤波测量噪声 |

---

## object_tracking.json — 颜色追踪配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `color_thresholds` | object | — | LAB 颜色空间阈值 `[L_min, L_max, A_min, A_max, B_min, B_max]` |
| `pid.yaw_kp` | float | `0.006` | 偏航 PID 比例系数 |
| `pid.distance_kp` | float | `0.002` | 距离 PID 比例系数 |
| `min_contour_area` | int | `100` | 最小轮廓面积（像素） |
| `blur_kernel_size` | int | `5` | 高斯模糊核大小 |
| `max_speed` | float | `0.3` | 最大追踪速度 (m/s) |

预定义颜色：`red`、`green`、`blue`、`yellow`、`black`、`white`

---

## line_following.json — 巡线配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `target_color` | string | `"black"` | 巡线目标颜色 |
| `color_thresholds` | object | — | LAB 颜色阈值（同 object_tracking） |
| `roi_zones` | array | — | 感兴趣区域，`y_start`/`y_end`（图像高度比例）+ `weight`（权重） |
| `pid.kp` | float | `0.008` | PID 比例系数 |
| `pid.ki` | float | `0.0` | PID 积分系数 |
| `pid.kd` | float | `0.002` | PID 微分系数 |
| `speed` | float | `0.2` | 巡线速度 (m/s) |
| `min_contour_area` | int | `50` | 最小轮廓面积 |

### ROI 区域说明

```
  图像顶部 (y=0.0)
  ────────────────
  │              │
  │   zone 3     │  y: 0.70-0.75  weight: 0.6（远处，权重低）
  │   zone 2     │  y: 0.80-0.85  weight: 0.8
  │   zone 1     │  y: 0.90-0.95  weight: 1.0（近处，权重高）
  ────────────────
  图像底部 (y=1.0)
```

---

## yolo_detector.json — YOLO 目标检测配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `model.name` | string | `"yolov8s"` | 模型名称（可选: yolov8n, yolov8s, yolov8m, yolov8l, yolov8x） |
| `model.path` | string | `"model/model_yolo/yolov8s.pt"` | 模型文件路径（支持自动发现） |
| `model.device` | string | `"cpu"` | 推理设备：`cpu` 或 `cuda` |
| `model.confidence_threshold` | float | `0.5` | 置信度阈值 |
| `model.iou_threshold` | float | `0.45` | NMS IoU 阈值 |
| `inference.input_size` | int | `640` | 输入图像尺寸 |
| `inference.max_detections` | int | `20` | 最大检测目标数 |
| `inference.classes` | int[] | `[]` | 目标类别过滤（空表示全部） |

---

## hand_gesture.json — 手势识别配置

基于 MediaPipe 的手势识别。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `max_hands` | int | `1` | 最大检测手数 |
| `detection_confidence` | float | `0.7` | 检测置信度阈值 |
| `tracking_confidence` | float | `0.5` | 跟踪置信度阈值 |
| `gestures` | object | — | 手势→动作映射 |

### 手势映射

| 手势 | 动作 |
|------|------|
| `fist` | `stop` — 停止 |
| `open_palm` | `forward` — 前进 |
| `thumbs_up` | `speed_up` — 加速 |
| `peace` | `turn_left` — 左转 |
| `ok` | `turn_right` — 右转 |

---

## lidar_controller.json — LiDAR 控制器配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `mode` | int | `0` | 工作模式：`0`=禁用，`1`=避障，`2`=跟随，`3`=巡逻 |
| `modes.obstacle_avoidance.threshold` | float | `0.6` | 避障距离阈值 (m) |
| `modes.obstacle_avoidance.speed` | float | `0.2` | 避障速度 (m/s) |
| `modes.obstacle_avoidance.scan_angle` | int | `240` | 扫描角度 (°) |
| `modes.following.target_distance` | float | `0.5` | 跟随目标距离 (m) |
| `modes.following.speed` | float | `0.2` | 跟随速度 (m/s) |
| `modes.patrol.speed` | float | `0.15` | 巡逻速度 (m/s) |
| `modes.patrol.radius` | float | `1.0` | 巡逻半径 (m) |
| `pid.yaw_kp` | float | `1.6` | 偏航 PID 比例 |
| `pid.yaw_kd` | float | `0.16` | 偏航 PID 微分 |

---

## calibration.json — 校准工具配置

硬件设备校准参数与校准结果存储。

### 底盘校准

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `linear.speed` | float | `0.2` | 线速度校准时的速度 (m/s) |
| `linear.duration` | float | `5.0` | 线速度校准持续时间（秒） |
| `linear.repeat_count` | int | `3` | 校准重复次数 |
| `angular.speed` | float | `1.0` | 角速度校准时的转速 (rad/s) |
| `angular.target_angle` | float | `6.2832` | 目标旋转角度（2π = 一圈） |
| `angular.repeat_count` | int | `3` | 校准重复次数 |
| `servo.step_size` | int | `10` | 舵机校准步长 |
| `servo.min_position` | int | `500` | 舵机最小位置 (μs) |
| `servo.max_position` | int | `2500` | 舵机最大位置 (μs) |

### IMU 校准

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `imu.sensor_matrix` | float[][] | 单位矩阵 | 传感器校正矩阵（3×3） |
| `imu.bias` | float[] | `[0, 0, 0]` | 加速度计偏差 [x, y, z] |
| `imu.calibrated` | bool | `false` | 是否已校准 |
| `imu.calibrated_at` | string\|null | `null` | 校准时间戳 |

### 摄像头校准

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `camera.resolution` | int[] | `[640, 480]` | 标定分辨率 |
| `camera.camera_matrix` | float[][] | 默认内参 | 相机内参矩阵（3×3） |
| `camera.distortion_coefficients` | float[] | `[0,0,0,0,0]` | 畸变系数（5 参数） |
| `camera.calibrated` | bool | `false` | 是否已校准 |
| `camera.calibrated_at` | string\|null | `null` | 校准时间戳 |

### LiDAR 校准

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `lidar.model` | string | `"ld19"` | LiDAR 型号 |
| `lidar.filters.angle_min_rad` | float | `-1.6` | 最小扫描角度 (rad) |
| `lidar.filters.angle_max_rad` | float | `1.6` | 最大扫描角度 (rad) |
| `lidar.filters.range_min_m` | float | `0.2` | 最小测量距离 (m) |
| `lidar.filters.range_max_m` | float | `12.0` | 最大测量距离 (m) |
| `lidar.calibrated` | bool | `false` | 是否已校准 |
| `lidar.calibrated_at` | string\|null | `null` | 校准时间戳 |

---

## models.json — 模型管理配置

AI 模型注册和管理。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `first_start` | bool | `false` | 是否首次启动（首次时下载模型） |
| `verify_by_loading` | bool | `true` | 是否通过实际加载验证模型（较慢但可靠） |

### 已注册模型

| 模型名 | 默认大小 | 说明 |
|--------|----------|------|
| `model_whisper` | `base` | OpenAI Whisper 语音识别模型，可选 `tiny`/`base`/`small`/`medium`/`large` |
| `model_nanotrack` | `sim` | NanoTrack 轻量化单目标跟踪模型，用于颜色追踪锁定后的持续跟踪 |

---

## action_registry.json — 共享动作目录

`config/action_registry.json` 是机器人端、后端、Monitor 和前端共同使用的产品级动作目录。生产路径必须以该文件为动作来源，不应再从 `config/llm_agent.json` 维护单独的生产动作表。

| 字段 | 类型 | 说明 |
|------|------|------|
| `registry_version` | string | 动作目录版本，随项目 release 管理 |
| `actions[].op` | string | 产品级动作 ID，如 `move.forward`、`mapping.start` |
| `actions[].params_schema` | object | 参数 JSON Schema，用于 planner/backend/frontend 校验 |
| `actions[].risk_level` | string | 风险等级，用于确认卡、语音确认和 Monitor 权限 |
| `actions[].capability_required` | string | 所需能力，结合 capability manifest 判定 available/degraded/unavailable/unsupported |
| `actions[].adapter_type` | string | 执行适配类型，当前以 EventBus adapter 为主 |
| `actions[].adapter_target` | object | 机器人侧真实事件/工作流目标 |
| `actions[].observation` | object | 成功/失败观察事件和超时规则 |

后端通过 `backend/shared_action_registry.py` 读取同一份 registry，生成 LLM tool schema，并把旧别名（如 `forward`、`stop`、`set_led`）归一化为产品级 op。后端返回的 `accepted` 只表示命令已发往设备通道，不表示机器人动作最终成功。

---

## llm_agent.json — LLM Agent 配置（v2.0 升级）

### 生产语义管线

`llm_agent` 现在是语义入口/兼容层。生产默认配置应开启 `semantic_pipeline.enabled=true`，并保持 `semantic_pipeline.legacy_direct_dispatch_enabled=false`。关键词和 LLM action 输出应提交 `SemanticRequestEvent`，由 `semantic_planner` 和 `plan_executor` 按共享 Action Registry 执行。

#### preconditions — 前置条件

每个 `action_registry.json` 条目可配置 `preconditions` 字段：

```json
{
    "preconditions": {
        "description": "前置条件说明",
        "checks": [
            {
                "state_key": "hal.camera.is_open",
                "expected": true,
                "message": "摄像头未启动"
            }
        ]
    }
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `preconditions.description` | string | 前置条件说明文本 |
| `preconditions.checks` | array | 检查项列表 |
| `checks[].state_key` | string | 要检查的 StateStore 键 |
| `checks[].expected` | any | 期望值 |
| `checks[].message` | string | 检查失败时的 TTS 提示语 |

#### 新增校准动作

| 动作名 | 事件类 | 说明 |
|--------|--------|------|
| `calibrate_imu` | `HardwareCalibrationStartEvent` | 校准 IMU 传感器，需要保持静止约 30 秒 |
| `calibrate_camera` | `HardwareCalibrationStartEvent` | 校准摄像头畸变参数，需要棋盘格标定板 |
| `calibrate_lidar` | `HardwareCalibrationStartEvent` | 配置 LiDAR 滤波参数 |
| `calibration_status` | `HardwareCalibrationStartEvent` | 查询各设备校准状态 |

#### 新增 LiDAR 模式控制动作

| 动作名 | 事件类 | mode 值 | 说明 |
|--------|--------|---------|------|
| `set_lidar_avoid` | `LidarModeChangeEvent` | `1` | 开启避障模式 |
| `set_lidar_follow` | `LidarModeChangeEvent` | `2` | 开启跟随模式 |
| `set_lidar_guard` | `LidarModeChangeEvent` | `3` | 开启守卫模式（面向最近物体） |
| `set_lidar_off` | `LidarModeChangeEvent` | `0` | 关闭 LiDAR 行为控制 |

---

## prompts/robot_assistant.md — 系统提示词

LLM Agent 的系统提示词模板，定义了意图分类和输出格式。

### 输出格式

LLM 返回 JSON 格式，包含以下字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `intent` | string | 意图类型：`question` / `command` / `calibration` / `config` |
| `action` | string[] | 动作函数调用列表（如 `["object_tracking('red')"]`） |
| `response` | string | TTS 回复文本（10-30 字） |
| `need_confirm` | bool | 是否需要用户确认（危险/不可逆操作） |
| `need_vision` | bool | 是否需要视觉信息（多模态场景） |

### 模板变量

| 变量 | 说明 |
|------|------|
| `{{actions}}` | 运行时注入的可用动作列表（来自共享 `config/action_registry.json`） |
| `{{platform}}` | 当前平台类型（测试/小车） |
| `{{knowledge}}` | RAG 知识库检索结果 |

---

## slam.json — SLAM 建图配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `map.resolution` | float | `0.05` | 地图分辨率 (m/格) |
| `map.width` | int | `200` | 地图宽度（格数） |
| `map.height` | int | `200` | 地图高度（格数） |
| `map.origin_x` | float | `-5.0` | 地图原点 X (m) |
| `map.origin_y` | float | `-5.0` | 地图原点 Y (m) |
| `save_path` | string | `"maps/"` | 地图保存路径 |
| `auto_save_interval` | int | `30` | 自动保存间隔（秒） |

---

## autonomous_exploration.json — 自主探索配置

自主探索模块消费 SLAM 栅格、融合定位位姿和导航状态，从已知空闲区域边缘选择 frontiers，发布 `GoalPoseEvent` 驱动导航。frontier 队列为空后可返回起点并触发 `SlamSaveMapEvent`；可恢复失败会按比例收缩探索半径，no-go 区域不会被选为目标。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `frontier_stride` | int | `3` | 扫描栅格前沿的步长，越小越精细但越耗时 |
| `min_frontier_distance` | float | `0.35` | 目标距离当前位姿的最小距离 |
| `goal_yaw` | float | `0.0` | 下发探索目标时使用的默认航向 |
| `failure_shrink_ratio` | float | `0.75` | 导航失败后探索半径收缩比例 |
| `min_radius_m` | float | `1.0` | 探索半径低于该值后判定探索失败 |
| `no_go_zones` | array | `[]` | 简单 no-go 区域，支持 `circle` 和 `rect` |

---

## localization_fusion.json — 定位融合配置

定位融合模块消费 `OdometryUpdateEvent`、`SensorDataEvent(imu)`、`LidarScanEvent` 和 `MapUpdateEvent`，输出 `LocalizationPoseEvent`、`LocalizationQualityEvent` 以及 `localization.*` 状态键。当前实现基于代码已确认的命令里程计、IMU 和 LiDAR scan-to-scan 匹配，不伪造外部 RF2O 或轮速反馈；只有当真实 LiDAR scan 匹配置信度达标时，扫描增量才参与位姿融合。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `quality.confidence_min` | float | `0.55` | 导航可用的最低定位置信度 |
| `quality.odom_timeout_s` | float | `1.0` | 命令里程计最大新鲜度窗口 |
| `quality.imu_timeout_s` | float | `2.0` | IMU 最大新鲜度窗口 |
| `quality.scan_timeout_s` | float | `2.0` | LiDAR 扫描质量最大新鲜度窗口 |
| `quality.min_scan_points` | int | `12` | LiDAR 扫描质量满分所需最少点数 |
| `fusion.yaw_gyro_alpha` | float | `0.25` | 航向融合中 IMU 陀螺积分权重 |
| `scan_matching.enabled` | bool | `true` | 是否启用 LiDAR scan-to-scan 增量匹配 |
| `scan_matching.min_points` | int | `24` | 参与匹配所需最少有效扫描点 |
| `scan_matching.acceptance` | float | `0.45` | 扫描匹配参与融合的最低置信度 |
| `scan_matching.pose_weight` | float | `0.45` | 扫描匹配位姿对融合位姿的权重 |
| `scan_matching.max_translation_m` | float | `0.35` | 单帧扫描匹配允许的最大平移增量 |
| `scan_matching.max_yaw_rad` | float | `0.35` | 单帧扫描匹配允许的最大航向增量 |
| `scan_matching.profile_bins` | int | `90` | 扫描距离轮廓角度分桶数量 |
| `map_gate.required` | bool | `true` | 是否要求已接受/激活地图才能给出导航可用位姿 |
| `map_gate.accept_local_map_updates` | bool | `false` | 是否把本地 `MapUpdateEvent` 直接视为已接受地图；生产默认关闭 |

---

## navigation.json — 自主导航配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `planner.type` | string | `"astar"` | 全局路径规划算法 |
| `planner.resolution` | float | `0.05` | 规划分辨率 (m) |
| `planner.inflation_radius` | float | `0.2` | 障碍物膨胀半径 (m) |
| `local_planner.type` | string | `"dwa"` | 局部规划算法 (DWA) |
| `local_planner.max_speed` | float | `0.3` | 最大速度 (m/s) |
| `local_planner.max_angular_speed` | float | `1.0` | 最大角速度 (rad/s) |
| `local_planner.lookahead_distance` | float | `0.5` | 前瞻距离 (m) |
| `goal_tolerance.xy` | float | `0.1` | 目标位置容差 (m) |
| `goal_tolerance.yaw` | float | `0.1` | 目标航向容差 (rad) |
| `localization_gate.enabled` | bool | `true` | 是否启用导航前定位/地图门禁 |
| `localization_gate.use_fused_pose` | bool | `true` | 是否优先使用 `LocalizationPoseEvent` 作为导航当前位姿 |
| `localization_gate.min_pose_confidence` | float | `0.55` | 导航启动和运行期间要求的最低定位置信度 |
| `localization_gate.require_accepted_map` | bool | `true` | 是否要求 `localization.map.accepted=true` 才允许导航 |
| `dynamic_obstacles.ttl_s` | float | `1.5` | 感知融合/LiDAR 临时障碍物在导航层保留时间 |
| `dynamic_obstacles.progress_timeout_s` | float | `2.5` | 导航距离长期无进展后触发卡滞恢复的超时 |
| `dynamic_obstacles.min_progress_delta` | float | `0.03` | 认为导航有进展所需的最小剩余距离下降量 |

---

## llm_service.json — LLM 接口管理配置

管理多个 LLM Provider 的连接和模型选择。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `default_provider` | string | `"aliyun"` | 默认使用的 Provider |
| `custom_providers_path` | string | `""` | 自定义 Provider 路径（可选） |
| `request_timeout` | float | `30.0` | 请求超时（秒） |
| `max_retries` | int | `2` | 最大重试次数 |

### providers — Provider 配置

#### aliyun（阿里云通义千问）

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `class` | string | `"AliyunLLMProvider"` | Provider 类名 |
| `enabled` | bool | `true` | 是否启用 |
| `api_key` | string | `""` | API Key（从 `cloud_api.json` 或环境变量读取） |
| `base_url` | string | `"https://dashscope.aliyuncs.com/..."` | API 基础 URL |
| `models.default` | string | `"qwen-max-latest"` | 默认文本模型 |
| `models.vision` | string | `"qwen-vl-max-latest"` | 视觉模型 |

#### openai

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `false` | 是否启用 |
| `api_key` | string | `""` | OpenAI API Key |
| `base_url` | string | `"https://api.openai.com/v1"` | API URL |
| `models.default` | string | `"gpt-4o"` | 默认模型 |

---

## teleop.json — 遥控控制配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `input_source` | string | `"auto"` | 输入源：`auto`/`usb_gamepad`/`stm32` |
| `drive_mode` | string | `"trigger"` | 驱动模式：`trigger`(RT 前进 / LT 后退) 或 `stick`(左摇杆 Y 控速) |
| `max_linear_speed` | float | `0.35` | 最大线速度 (m/s) |
| `max_angular_speed` | float | `1.5` | 最大角速度 (rad/s) |
| `deadzone` | float | `0.1` | 摇杆死区 |
| `poll_rate` | int | `20` | 轮询频率 (Hz) |
| `speed_scale_step` | float | `0.1` | 速度档位步长 |
| `initial_speed_scale` | float | `0.5` | 初始速度档位 |
| `button_mapping` | object | — | 小车 / 测试平台按键映射 |

> `teleop` 当前统一使用 `button_mapping`。MonitorAPI 热重载时重启的是子模块 key `teleop`，不是类名 `TeleopController`。历史小狗手柄映射已迁入 `bak/puppy/ac_fs32/`。

### button_mapping — 按键映射

| 按键 | 功能 |
|------|------|
| `BTN_SOUTH` (A) | 紧急停止 |
| `BTN_EAST` (B) | 蜂鸣器 |
| `BTN_WEST` (X) | LED 开关 |
| `BTN_NORTH` (Y) | RGB 开关 |
| `BTN_TL` (LB) | 减速 |
| `BTN_TR` (RB) | 加速 |

## simulation_runtime.json — 后端仿真接管配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用后端仿真运行时 |
| `auto_start` | bool | `true` | 是否随系统启动 |
| `update_rate` | float | `20.0` | 仿真主循环频率 (Hz) |
| `lidar_rate` | float | `5.0` | 虚拟 LiDAR 发布频率 (Hz) |
| `lidar_range_max` | float | `5.0` | 虚拟 LiDAR 最大量程 (m) |
| `lidar_angle_increment_deg` | float | `1.0` | 虚拟 LiDAR 角分辨率 (deg) |
| `battery_mv` | int | `7400` | 仿真电池电压 (mV) |
| `default_obstacles` | object[] | `[]` | 默认障碍物列表，支持 `rect` / `circle` |

> 仿真激活后，`simulation_runtime` 会统一接管 `ChassisMoveEvent`、`ChassisStopEvent`、`ChassisPresetActionEvent` 以及 LED / RGB / Buzzer / OLED / 传感器请求，并发布标准 `OdometryUpdateEvent`、`LidarScanEvent`、`ChassisStatusEvent` 供导航、SLAM 和感知模块复用。

---

## cloud_api.json — 云端 API 配置

> ⚠️ **此文件已被 `.gitignore` 忽略，不会提交到 Git 仓库。** 包含 API 密钥等敏感信息。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `aliyun.api_key` | string | `""` | 阿里云 API Key（ASR/TTS 使用） |
| `aliyun.base_url` | string | `"https://dashscope.aliyuncs.com/..."` | API 基础 URL |
| `aliyun.asr_model` | string | `"paraformer-realtime-v2"` | 在线语音识别模型 |
| `aliyun.tts_model` | string | `"sambert-zhinan-v1"` | 在线语音合成模型 |

> **注意**：LLM 相关的 API 配置已移至 `llm_service.json`。此文件仅用于 ASR/TTS 云端服务。

---

## fall_detection.json — 跌倒检测配置

跌倒检测模块 (MoveNet TFLite) 配置。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `model_path` | string | `""` | 模型文件路径（空则使用默认路径） |
| `max_fps` | int | `10` | 最大推理帧率 |
| `buffer_size` | int | `3` | 时序缓冲帧数 |
| `confirm_count` | int | `2` | 确认跌倒所需的最小帧数（≥N/buffer_size 帧判定） |
| `fall_threshold_ratio` | float | `0.75` | 跌倒判定宽高比阈值 |
| `enable_buzzer` | bool | `true` | 跌倒时是否触发蜂鸣器警报 |
| `enable_distress_motion` | bool | `false` | 跌倒时是否执行求救动作 |
| `alert_cooldown` | float | `10.0` | 警报冷却时间（秒） |

---

## mqtt_client.json — MQTT 客户端配置

MQTT 客户端配置，用于机器人与服务器双向通信。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `false` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `device_id` | string | `""` | 设备唯一标识 |
| `topic_prefix` | string | `"ac_fs32"` | MQTT 主题前缀 |
| `telemetry_interval` | float | `5.0` | 遥测数据上报间隔（秒） |
| `heartbeat_interval` | float | `30.0` | 心跳间隔（秒） |

### broker — 服务器连接

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `broker.host` | string | `"fs.k1d.tech"` | MQTT 服务器地址 |
| `broker.port` | int | `8883` | 服务器端口 |
| `broker.keepalive` | int | `60` | 保活间隔（秒） |
| `broker.username` | string | `""` | 用户名 |
| `broker.password` | string | `""` | 密码 |
| `broker.use_tls` | bool | `true` | 是否使用 TLS 加密 |

### topics — 主题配置

| 字段 | 类型 | 说明 |
|------|------|------|
| `topics.telemetry` | object | 遥测主题（QoS 0，含上报间隔） |
| `topics.status` | object | 状态主题（QoS 1，retain） |
| `topics.events` | object | 事件主题（QoS 1） |
| `topics.control` | object | 控制主题（QoS 1） |
| `topics.config` | object | 配置主题（QoS 1） |

---

## nano_tracker.json — NanoTrack 目标追踪配置

NanoTrack 轻量级单目标追踪模块配置。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `backbone_model` | string | `"nanotrack_backbone_sim.onnx"` | 骨干网络模型文件名 |
| `neckhead_model` | string | `"nanotrack_head_sim.onnx"` | 头部网络模型文件名 |
| `model_dir` | string | `""` | 模型文件目录（空则使用默认路径） |
| `auto_follow` | bool | `false` | 是否自动跟随目标（发布 ChassisMoveEvent） |
| `max_lost_frames` | int | `30` | 目标丢失最大帧数（超过则进入 LOST 状态） |
| `max_linear_speed` | float | `0.2` | 最大线速度 (m/s) |
| `max_angular_speed` | float | `1.0` | 最大角速度 (rad/s) |
| `angular_dead_zone` | int | `20` | 角速度死区（像素） |
| `target_area_ratio` | float | `0.15` | 目标面积占比阈值 |

### pid — PID 控制参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `pid.angular_kp` | float | `0.003` | 角速度比例系数 |
| `pid.angular_ki` | float | `0.0` | 角速度积分系数 |
| `pid.angular_kd` | float | `0.0001` | 角速度微分系数 |
| `pid.linear_kp` | float | `0.002` | 线速度比例系数 |
| `pid.linear_ki` | float | `0.0` | 线速度积分系数 |
| `pid.linear_kd` | float | `0.0` | 线速度微分系数 |

---

## qr_detector.json — QR 码检测配置

QR 码检测模块配置。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `max_fps` | int | `5` | 最大检测帧率 |
| `dedup_cooldown` | float | `3.0` | 去重冷却时间（秒，相同数据在此期间不重复发布） |

---

## servo_deviation.json — 舵机偏差数据

舵机零位偏移校准数据，由校准工具自动生成。格式为舵机 ID → 偏差值的键值映射。

```json
{"1": 77, "2": -20, "3": -37, ...}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `<servo_id>` | int | 舵机偏差值（正负整数），键为舵机 ID 字符串 |

> **注意**: 此文件由 `calibration` 子模块的舵机偏差校准功能自动写入，通常不需要手动编辑。

---

## situp_counter.json — 仰卧起坐计数配置

历史 PuppyFit 仰卧起坐计数模块配置。活跃系统已归档，文件已迁入 `bak/puppy/ac_fs32/config/situp_counter.json`。

当前文档不再展开该配置字段；如需查看历史参数与阈值，请直接阅读归档配置文件。

---

## workflows.json — 工作流定义配置

预设工作流定义，由 WorkflowEngine 加载执行。

| 字段 | 类型 | 说明 |
|------|------|------|
| `workflows` | array | 工作流定义列表 |
| `workflows[].id` | string | 工作流唯一标识 |
| `workflows[].name` | string | 工作流名称 |
| `workflows[].description` | string | 工作流描述 |
| `workflows[].trigger` | string | 语音触发词 |
| `workflows[].category` | string | 分类：`behavior` / `navigation` / `vision` / `interaction` / `system` / `safety` |
| `workflows[].steps` | array | 步骤列表（DAG 定义） |
| `workflows[].steps[].id` | string | 步骤 ID |
| `workflows[].steps[].type` | string | 步骤类型：`publish_event` / `wait_event` / `check_state` / `module_action` / `delay` / `tts_notify` |
| `workflows[].steps[].depends_on` | string[] | 依赖的步骤 ID 列表 |

### 预设工作流

| ID | 名称 | 分类 | 触发词 |
|----|------|------|--------|
| `follow_person` | 人员跟随 | behavior | "跟着我" |
| `stop_follow` | 停止跟随 | behavior | "别跟了" |
| `obstacle_avoid` | 避障模式 | navigation | "打开避障" |
| `emergency_stop` | 紧急停止 | safety | "紧急停止" |
| `object_tracking` | 目标追踪 | vision | "追踪红色" |
| `line_following` | 巡线模式 | navigation | "开始巡线" |
| `self_check` | 系统自检 | system | "系统自检" |
| `voice_interaction` | 语音交互 | interaction | "开始对话" |

---

## ws_streamer.json — WebSocket 流配置

WebSocket 流数据客户端配置，用于高带宽数据传输。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `false` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `server_url` | string | `"wss://fs.k1d.tech/ws/stream"` | WebSocket 服务器地址 |
| `device_id` | string | `""` | 设备唯一标识 |
| `max_fps` | int | `10` | 最大发送帧率 |
| `stream_types` | string[] | `["lidar"]` | 启用的流类型 |

### compression — 压缩配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `compression.use_msgpack` | bool | `true` | 使用 msgpack 二进制序列化（比 JSON 小 40-60%） |

---

## Camera Stream (MJPEG) — 摄像头流配置

摄像头 MJPEG 流通过后端 `/api/streams/{device_id}/camera.mjpg` 端点中继，由 `backend.streaming.camera_relay` 模块管理。

### 认证方式

MJPEG 流支持两种认证方式（优先级从高到低）：

1. **HTTP Authorization 头** — 标准 `Bearer <token>` 方式
2. **URL Query 参数** — `?token=<jwt>`，供 `<img>` / `<image>` 等无法发 HTTP 头的 HTML 元素使用

后端 `_auth_mjpeg` 依赖函数自动检测并 fallback。

### 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `GET /api/streams/{device_id}/camera.mjpg` | MJPEG 流 | `multipart/x-mixed-replace` 逐帧推送 JPEG |
| `GET /api/streams/{device_id}/camera/latest` | 单帧 | 返回最新一帧 JPEG |
| `GET /api/streams/{device_id}/camera/status` | 状态 | 返回中继状态（可用性、帧计数等） |

### 流参数

| 参数 | 值 | 说明 |
|------|------|------|
| Content-Type | `multipart/x-mixed-replace; boundary=frame` | MJPEG 标准格式 |
| 帧率 | ~10 fps（每帧间隔 100ms） | 受 `camera_relay` 推送速率控制 |
| 无帧时行为 | 503 Service Unavailable | 不生成占位图 |
| 响应头字段 | `X-Source-Mode`, `X-Frame-Sequence` | 透传帧元信息 |

### 前端集成

```javascript
import { deviceApi } from '@/api/modules/device'

// 构造带 JWT 的流 URL
const url = deviceApi.getCameraStreamUrl('device-123')
// → http://host:8000/api/streams/device-123/camera.mjpg?token=eyJhbGc...

// UniApp <image> 标签加载
<image :src="url" mode="aspectFill" @load="..." @error="..." />
```

### 注意事项

- MJPEG 流仅在设备有真实相机帧时可用，无帧时返回 503
- Token 过期后流会断开，前端需刷新 token 并重新连接
- 前端权限控制：仅 `admin`、`teacher`、`viewer`、`operator` 角色可查看
