# AC_FS32 配置参考手册

> **版本**: v1.26.0
> **更新**: 2026/03/23
> 本文档详细说明 `config/` 目录下所有配置文件的字段含义和使用方法。

---

## 目录

- [通用说明](#通用说明)
- [system.json — 系统级配置](#systemjson--系统级配置)
- [submodules.json — 子模块注册与启用](#submodulesjson--子模块注册与启用)
- [hal.json — 硬件抽象层配置](#haljson--硬件抽象层配置)
- [controller.json — 底盘控制器配置](#controllerjson--底盘控制器配置)
- [controller_quadruped.json](#controller_quadrupedjson)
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
- [llm_agent.json — LLM Agent 配置](#llm_agentjson--llm-agent-配置v20-升级)
- [prompts/robot_assistant.md — 系统提示词](#promptsrobot_assistantmd--系统提示词)
- [slam.json — SLAM 建图配置](#slamjson--slam-建图配置)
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
- [situp_counter.json — 仰卧起坐计数配置](#situp_counterjson--仰卧起坐计数配置)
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
| `platform.type` | int | `0` | 平台类型：`0`=测试（Windows），`1`=小车（Ackermann），`2`=小狗（Quadruped） |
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

> **注意**：环境变量 `AC_FS32_PLATFORM` 优先于 `platform.type` 配置。可选值：`test`、`car`、`dog`。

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
| `situp_counter` | `SitupCounter` | 仰卧起坐计数 |

### 启动模式分类

| 模式 | 模块 | 说明 |
|------|------|------|
| `auto_start: true` | logger, wakeup_word, text_to_speech, controller, simulation_runtime, teleop, llm_service, interaction_manager, mqtt_client, ws_streamer, perception_fusion | 服务型/常驻型，初始化后自动启动 |
| `auto_start: false` | voice_recognition, object_tracking, line_following, yolo_detector, hand_gesture, lidar_controller, slam, navigation, llm_agent, person_follower, nano_tracker, fall_detection, qr_detector, situp_counter, calibration | 事件触发型，初始化并订阅事件，收到特定事件后启动 |

> **effective platform 语义**：`system.platform` / `system.effective_platform` 表示当前业务层应按哪个平台运行；硬件真实平台保留在 `system.physical_platform`，主要用于 HAL 初始化和诊断。进入仿真后，`simulation_runtime` 会把 effective platform 切到所选 `car` / `dog`。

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

> **小狗平台串口探测**：当 `system.json` 的 `platform.type=2`（小狗）时，若配置的设备路径打开失败，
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

四足机器人（小狗平台）底盘控制器配置。当 `system.json` 中 `platform.type=2` 时加载。

### 基本结构

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `kinematics_type` | string | `"quadruped"` | 运动学类型 |
| `chassis_type` | string | `"quadruped"` | 底盘类型 |
| `enabled` | bool | `true` | 是否启用 |
| `auto_start` | bool | `false` | 是否自动启动 |

### geometry — 躯体几何参数

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `body_length` | float | `0.20` | 躯干长度 (m) |
| `body_width` | float | `0.15` | 躯干宽度 (m) |
| `upper_leg_length` | float | `0.06` | 大腿长度 (m) |
| `lower_leg_length` | float | `0.06` | 小腿长度 (m) |

### legs — 腿部配置

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `count` | int | `4` | 腿数量 |
| `servos_per_leg` | int | `2` | 每腿舵机数 |
| `servo_map` | object | — | 腿名 → 舵机 ID 列表映射 |

`servo_map` 示例：
```json
{
    "right_front": [1, 2],
    "left_front": [3, 4],
    "right_rear": [5, 6],
    "left_rear": [7, 8]
}
```

### gaits — 步态预设

每种步态包含 4 个参数：

| 参数 | 类型 | 说明 |
|------|------|------|
| `overlap_time` | float | 支撑相重叠时间 (s) |
| `swing_time` | float | 摆动相时间 (s) |
| `clearance_time` | float | 离地间隙时间 (s) |
| `z_clearance` | float | 抬脚高度 (cm) |

预设步态：`fast`, `slow`, `walk`, `trot`, `amble`, `crawl`, `dance`, `mark_time`

### stances — 姿态预设

每种姿态包含：

| 参数 | 类型 | 说明 |
|------|------|------|
| `height` | float | 机体高度 (cm，负值) |
| `pitch` | float | 俯仰角 (度) |
| `roll` | float | 横滚角 (度) |
| `x_shift` | float | 重心偏移 (cm) |

预设姿态：`stand`, `lie_down`, `look_down`, `look_down_10deg`, `look_down_20deg`, `look_down_30deg`, `stand_low`

### self_balancing — IMU 自平衡

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `false` | 是否启用自平衡 |
| `update_rate` | int | `100` | 更新频率 (Hz) |
| `filter_k2` | float | `0.02` | 互补滤波系数 |

### arm — 机械臂

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用机械臂 |
| `servo_ids` | int[] | `[9, 10, 11]` | 机械臂舵机 ID |
| `default_position` | object | `{x:8.51, y:0, z:3.3}` | 默认位置 (cm) |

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
| `wakeup_word` | string[] | `["小车", "小狗"]` | 唤醒词列表 |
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

## llm_agent.json — LLM Agent 配置（v2.0 升级）

### 新增字段

v2.0 版本新增了前置条件检查和更多动作注册。

#### preconditions — 前置条件

每个 `action_registry` 条目可配置 `preconditions` 字段：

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
| `{{actions}}` | 运行时注入的可用动作列表（来自 `action_registry`） |
| `{{platform}}` | 当前平台类型（测试/小车/小狗） |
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
| `button_mapping_dog` | object | — | 小狗平台按键映射 |
| `dog_actions` | string[] | `[]` | 小狗 `action_cycle` 循环动作列表，为空时使用默认动作 |
| `stance` | object | — | 小狗姿态微调步长、范围和初始值 |
| `gaits` | string[] | — | 小狗步态循环列表 |

> `teleop` 会根据 effective platform 在 `button_mapping` 与 `button_mapping_dog` 之间自动切换。MonitorAPI 热重载时重启的是子模块 key `teleop`，不是类名 `TeleopController`。

### button_mapping — 按键映射

| 按键 | 功能 |
|------|------|
| `BTN_SOUTH` (A) | 紧急停止 |
| `BTN_EAST` (B) | 蜂鸣器 |
| `BTN_WEST` (X) | LED 开关 |
| `BTN_NORTH` (Y) | RGB 开关 |
| `BTN_TL` (LB) | 减速 |
| `BTN_TR` (RB) | 加速 |

### button_mapping_dog — 小狗按键映射

| 按键 | 功能 |
|------|------|
| `BTN_SOUTH` (A) | 紧急停止 |
| `BTN_EAST` (B) | 降低高度 |
| `BTN_WEST` (X) | 提高高度 |
| `BTN_NORTH` (Y) | 步态循环 |
| `BTN_TL` (LB) | 俯仰下调 |
| `BTN_TR` (RB) | 俯仰上调 |
| `BTN_SELECT` | 减速 |
| `BTN_START` | 加速 |
| `BTN_THUMBL` | 回中 / Go Home |
| `BTN_THUMBR` | `dog_actions` 动作循环 |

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

> 仿真激活后，`simulation_runtime` 会统一接管 `ChassisMoveEvent`、`ChassisStopEvent`、`ChassisPresetActionEvent`、全部 `Puppy*` 事件以及 LED / RGB / Buzzer / OLED / 传感器请求，并发布标准 `OdometryUpdateEvent`、`LidarScanEvent`、`ChassisStatusEvent` 供导航、SLAM 和感知模块复用。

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

仰卧起坐计数模块配置（基于 MoveNet 姿态估计）。

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `enabled` | bool | `true` | 是否启用模块 |
| `auto_start` | bool | `false` | 是否自动启动 |
| `model_path` | string | `""` | 模型文件路径（空则使用默认路径） |
| `max_fps` | int | `10` | 最大推理帧率 |
| `up_angle` | float | `0.42` | "起"状态角度阈值 (cos 值) |
| `down_angle` | float | `0.87` | "坐"状态角度阈值 (cos 值) |
| `motion_frames` | int | `3` | 状态转换所需连续帧数（去抖） |
| `init_length` | int | `4` | 初始化阶段采样帧数 |
| `init_angle_tolerance` | float | `0.005` | 初始化角度容差 |
| `min_confidence` | float | `0.2` | 关键点最低置信度 |
| `default_duration_sec` | int | `60` | 默认运动时长（秒） |
| `enable_tts` | bool | `true` | 是否启用语音播报 |
| `encourage_interval` | int | `10` | 鼓励播报间隔（秒） |
| `enable_mqtt_report` | bool | `true` | 是否通过 MQTT 上报健身数据 |

### servo — 舵机控制

| 字段 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `servo.enabled` | bool | `true` | 是否启用舵机控制 |
| `servo.type` | string | `"bus"` | 舵机类型（`bus` / `pwm`） |
| `servo.camera_servo_id` | int | `1` | 摄像头舵机 ID |
| `servo.observe_position` | int | `500` | 观察位置 |
| `servo.rest_position` | int | `150` | 休息位置 |
| `servo.duration_ms` | int | `800` | 舵机运动时长（毫秒） |
| `servo.body_servo_ids` | int[] | `[9,10,11,12,13,14,15,16]` | 身体舵机 ID 列表 |
| `servo.body_crouch_positions` | int[][] | `[[9,500],...]` | 蹲伏姿态位置 |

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
