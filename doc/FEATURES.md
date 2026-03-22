# AC_FS32 完整功能列表

> **版本**: v1.25.0  
> **更新**: 2026/03/21  
> **说明**: 本文档详尽列举系统全部功能模块、CLI 接口、监控 API、配置项

---

## 一、CLI 命令行接口

### 启动命令

```bash
uv run python src/main.py [OPTIONS]
```

### 参数列表

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| (无参数) | — | — | 正常运行模式：启动硬件 → 加载子模块 → 进入事件循环 |
| `--init` | 布尔标志 | `False` | 首次初始化模式：下载模型、检查依赖、验证环境 |
| `--enable-reset-env` | 布尔标志 | `False` | 重置 `env_imported` 标记，从 `.env` 重新导入配置（需配合 `--init`） |
| `--test {quick,full}` | 可选参数 | `full` | 事件注入集成测试模式 |
| `--upload` | 布尔标志 | `False` | 上传模型到腾讯云 COS（需配合 `--init`，仅 Windows）|
| `--debug` | 布尔标志 | `False` | 调试模式：自动启用 Monitor 监控服务（无视 config 开关） |

### 运行模式详情

#### 正常模式（无参数）

```bash
uv run python src/main.py
```

**执行流程**: `MainController()` → `setup_hardware()` → `initialize_submodules()` → `start()` → `run()`  
**信号处理**: SIGTERM / SIGINT → 优雅关闭  
**退出码**: `0` = 正常退出

#### 初始化模式 (`--init`)

```bash
uv run python src/main.py --init
uv run python src/main.py --init --enable-reset-env
```

**执行流程**:
1. 设置 `first_start=True` 触发完整模型下载
2. 检查 11 个关键依赖包（PyTorch, Whisper, OpenCV, Piper, librosa, NumPy, PyAudio, pyserial, FastAPI, MediaPipe, seaborn）
3. 验证所有已注册模型的完整性
4. 输出汇总报告后退出

**退出码**: `0` = 全部就绪, `1` = 存在模型验证失败

#### 测试模式 (`--test`)

```bash
uv run python src/main.py --test           # 完整测试（Phase 1-6，默认）
uv run python src/main.py --test quick     # 快速自检（Phase 1-3）
uv run python src/main.py --test full      # 完整测试（Phase 1-6）
```

通过发布真实事件验证系统联通性，TTS 语音播报测试进度和结果。

| 阶段 | 测试内容 | 项数 |
|------|----------|------|
| Phase 1: 系统自检 | 核心组件 / HAL / 子模块 / 平台验证 | 14 |
| Phase 2: 事件总线 | 发布-订阅 / 多订阅者 / 继承链 / 取消订阅 / 字段完整性 | 5 |
| Phase 3: 核心模块 | TTS / 唤醒词 / 底盘 / MQTT / WS / LLM / 感知融合 / 交互管理 | 8 |
| Phase 4: 硬件外设 | 蜂鸣器 / LED / RGB / OLED / 传感器（仅实机） | 5 |
| Phase 5: 错误恢复 | 子系统错误 / 外部错误 / 急停+恢复 / 稳定性 | 4 |
| Phase 6: 工作流 | WorkflowEngine 状态查询与事件路由 | 2 |

**执行流程**: `setup_hardware()` → `initialize_submodules()` → `start(skip_startup_notify=True)` → `TestRunner.run()` → `shutdown_submodules()` → `stop()`  
**退出码**: `0` = 全部通过, `1` = 存在失败

#### 调试模式 (`--debug`)

```bash
uv run python src/main.py --debug         # 临时：仅本次运行生效
```

自动启用 Monitor 监控服务（即使 `system.json` 中 `monitor.enabled=false`）。
其余配置项（host/port 等）仍从 `system.json` 读取，若文件缺失则使用默认值。

**持久调试模式**：在 `.env` 中设置 `AC_FS32_DEBUG=true`，然后执行 `--init` 写入 `system.json`。
此后每次启动均自动启用调试，无需 `--debug` 参数。

```bash
# .env 中添加 AC_FS32_DEBUG=true 后
uv run python src/main.py --init          # 写入 system.json
uv run python src/main.py                 # 后续启动自动启用 debug
```

### 环境变量

| 变量名 | 说明 | 取值 |
|--------|------|------|
| `AC_FS32_DEBUG` | 持久调试模式（`--init` 写入 `system.json`） | `true` / `false` |
| `AC_FS32_PLATFORM` | 覆盖 `system.json` 平台类型 | `test` / `car` / `dog` |

### 模型下载工具 (v1.13.0)

```bash
python scripts/install_models.py [OPTIONS]
```

| 参数 | 说明 |
|------|------|
| (无参数) | 下载所有缺失模型 (Whisper/Piper/YOLOv5/NanoTrack) |
| `--status` | 检查所有模型安装状态 |
| `--only {whisper,piper,yolo,nanotrack}` | 仅下载指定模型 |
| `--verify` | 下载后加载验证模型可用性 |
| `--prefer-original` | 跳过 COS, 仅使用原始源下载 (GitHub/HuggingFace/OpenAI) |

**特性**: COS 为默认下载源 (国内加速), 原始源作为回退方案。绕过 HAL 导入链独立运行, 无需 pyaudio 等硬件依赖, 支持 Ctrl+C 中断。使用 `--prefer-original` 跳过 COS 直接用原始源

### COS 存储管理工具 (v1.14.0)

```bash
python scripts/cos_manager.py [COMMAND] [OPTIONS]
```

| 命令 | 说明 |
|------|------|
| `--init` | 创建 COS 存储桶 (公有读私有写) |
| `--upload` | 上传本地模型到 COS |
| `--status` | 查询 COS 上的模型状态 |
| `--download` | 从 COS 下载模型到本地 |
| `--only {piper,yolo,nanotrack,whisper}` | 仅操作指定模型 |
| `--secret-id <value>` | CLI 传入 SecretId (协作者使用, 优先于 CSV 文件) |
| `--secret-key <value>` | CLI 传入 SecretKey (协作者使用, 优先于 CSV 文件) |

**配置方案**:
- **项目所有者**: `.pri-tools/SecretKey.csv` + `.pri-tools/cos_config.json` (自动读取)
- **协作者**: 使用 `--secret-id` 和 `--secret-key` 参数传入凭证

---

## 二、机器人端 — 子模块 (22 个)

### 1. 底盘控制 (controller)

| 功能 | 说明 |
|------|------|
| Ackermann 运动学 | 前轮转向四轮车底盘，转弯半径约束 |
| Quadruped 步态 | 四足机器人步态控制 |
| 电机 PID 速度控制 | 闭环速度控制，可配置 PID 参数 |
| 里程计 | 编码器积分位姿估计 |
| 安全限速 | 最大线速度/角速度可配置 |
| 动作播放器 | 预录制动作序列回放 |
| 紧急停车 | 事件触发立即制动 |

### 2. 校准 (calibration)

| 功能 | 说明 |
|------|------|
| 线速度校准 | 前进定距自动校准轮径参数 |
| 角速度校准 | 原地旋转校准轮距参数 |
| 舵机偏差校准 | 逐路舵机零位偏移校准 |
| 舵机一键复位 | servo_reset_to_home() 所有舵机回初始位置 (v1.12.0) |
| 跨平台支持 | Windows GUI + Linux 终端两种模式 |

### 3. 遥控 (teleop)

| 功能 | 说明 |
|------|------|
| 键盘控制 | 本地键盘 WASD 遥控 |
| 手柄控制 | USB/蓝牙手柄摇杆映射 |
| SBUS 接收 | 航模遥控器 SBUS 信号解析 |

### 4. 导航 (navigation)

| 功能 | 说明 |
|------|------|
| A* 全局规划 | 栅格地图最短路径搜索 |
| DWA 局部规划 | 动态窗口法避障 |
| 事件驱动状态机 | IDLE→PLANNING→NAVIGATING→ARRIVED |
| 目标点导航 | 指定坐标自主导航 |
| 巡逻模式 | 多点循环巡逻 |

### 5. SLAM 建图 (slam)

| 功能 | 说明 |
|------|------|
| 2D 栅格地图 | 占据概率栅格，Bresenham 射线投射 |
| 三种模式 | 本地建图 / 远程建图 / 混合模式 |
| 地图保存/加载 | PNG + 元数据 JSON 持久化 |
| 增量更新 | 仅传输变化区域 (远程模式) |

### 6. LiDAR 控制 (lidar_controller)

| 功能 | 说明 |
|------|------|
| 扫描数据处理 | 激光点云解析、距离滤波 |
| PID 避障 | 动态障碍物规避 |
| 跟随模式 | 最近目标跟随 |
| 巡逻模式 | 预设路径巡逻 + 避障 |

### 7. 人员跟随 (person_follower)

| 功能 | 说明 |
|------|------|
| YOLO 人体检测 | 视觉目标识别 |
| LiDAR 距离融合 | 精确距离估计 |
| 双 PID 控制 | 距离 PID + 角度 PID |
| 状态机 | IDLE→SEARCHING→FOLLOWING→LOST |

### 8. 手势识别 (hand_gesture)

| 功能 | 说明 |
|------|------|
| MediaPipe Hands | 21 点手部关键点检测 |
| 手势分类 | 握拳/张开/指向/OK 等手势 |
| 手势→动作映射 | 可配置手势触发机器人动作 |
| 手部轨迹追踪 | 手部运动轨迹跟踪 |

### 9. 目标追踪 (object_tracking)

| 功能 | 说明 |
|------|------|
| LAB 颜色检测 | HSV/LAB 空间颜色目标识别 |
| PID 跟踪 | 视觉伺服追踪目标 |
| 多颜色支持 | 可配置追踪颜色 |

### 10. YOLO 检测 (yolo_detector)

| 功能 | 说明 |
|------|------|
| YOLOv5 推理 | 实时目标检测 |
| 多类别支持 | COCO 80 类 + 自定义模型 |
| 检测事件发布 | 检测结果作为事件广播 |

### 11. 巡线 (line_following)

| 功能 | 说明 |
|------|------|
| 多 ROI 检测 | 多区域颜色线检测 |
| PID 跟踪 | 偏差纠正控制 |
| 颜色可配置 | 支持不同颜色线 |

### 12. 感知融合 (perception_fusion)

| 功能 | 说明 |
|------|------|
| 多传感器融合 | LiDAR + 视觉 + 里程计 |
| 卡尔曼滤波 | 状态估计与噪声抑制 |
| 障碍物跟踪 | 持久 ID 跨帧跟踪 |
| 颜色追踪器 | OpenCV 颜色空间追踪 |
| 手势分类器 | MediaPipe 手势分类 |

### 13. 语音识别 (voice_recognition)

| 功能 | 说明 |
|------|------|
| Whisper 离线识别 | OpenAI Whisper 本地模型 |
| 阿里云在线识别 | Paraformer 在线 ASR |
| 流式识别 | 实时音频流处理 |
| 多语言支持 | 中文/英文自动检测 |

### 14. 语音合成 (text_to_speech)

| 功能 | 说明 |
|------|------|
| Piper 离线合成 | ONNX 模型本地 TTS |
| 阿里云在线合成 | Sambert 在线 TTS |
| 语速/音量/音调 | 可配置参数 |
| 音频流输出 | 直接播放或存储 |
| float32→int16 转换 | Piper 输出格式自动适配 ALSA 设备 (v1.7.1) |
| ALSA 分块写入 | 按 period_size 分块避免缓冲区溢出 (v1.7.1) |
| audio_output 通道 | 通过 `get_channel("audio_output")` 正确路由 (v1.7.1) |

### 15. 唤醒词 (wakeup_word)

| 功能 | 说明 |
|------|------|
| 软件 VAD | 能量检测 + 语音活动检测 |
| WonderEcho Pro | 硬件唤醒词模块 |
| 灵敏度可调 | 配置文件调节 |
| 噪声抑制 | 环境噪声过滤 |
| TTS 唤醒反馈 | 检测到唤醒词后自动播报"我在听" (v1.7.2) |

### 16. LLM 服务 (llm_service)

| 功能 | 说明 |
|------|------|
| 多 Provider | Ollama / OpenAI / 阿里云 / 自定义 |
| 运行时切换 | 不重启切换模型提供商 |
| Prompt 模板 | Jinja2 模板管理 |
| RAG 知识库 | 本地知识文档检索增强 |

### 17. LLM Agent (llm_agent)

| 功能 | 说明 |
|------|------|
| 三级语义理解 | 关键词匹配(0ms) → Ollama(本地) → 在线 LLM |
| 动作分发 | 自然语言 → 事件映射 |
| 预制指令集 | 42 条标准指令（运动/语音/导航/外设/系统） |
| 配置驱动 | JSON 定义指令映射关系 |

### 18. 交互管理 (interaction_manager)

| 功能 | 说明 |
|------|------|
| 多模态编排 | 唤醒 → ASR → LLM → TTS → 动作 |
| 多轮对话 | 上下文维护 |
| 超时管理 | 无输入自动退出对话 |

### 19. 日志 (logger)

| 功能 | 说明 |
|------|------|
| 分级日志 | DEBUG/INFO/WARNING/ERROR |
| 文件 + 控制台 | 双输出通道 |
| 自动轮转 | 日志文件大小/时间轮转 |
| 分类标签 | [Category] 前缀标记 |

### 20. MQTT 客户端 (mqtt_client)

| 功能 | 说明 |
|------|------|
| 遥测上报 | 电池/IMU/CPU 定时上报 |
| 远程控制接收 | 接收并转发控制指令 |
| 事件推送 | 系统事件上报后端 |
| 配置推送 | 接收远程配置更新 |
| QoS 支持 | QoS 0 (遥测) / QoS 1 (控制) |

### 21. WebSocket 流 (ws_streamer)

| 功能 | 说明 |
|------|------|
| LiDAR 点云流 | msgpack 二进制编码 |
| 地图数据流 | zlib 压缩增量传输 |
| 自动重连 | 断线重连机制 |

### 22. 跌倒检测 (fall_detection)

| 功能 | 说明 |
|------|------|
| MoveNet TFLite 推理 | 17 关键点人体姿态估计，支持 aarch64 |
| 3帧时序缓冲 | ≥2/3 帧判定跌倒，降低误报 |
| 跌倒/恢复事件 | FallDetectedEvent / FallRecoveredEvent |
| 蜂鸣器警报 | 跌倒时自动触发蜂鸣器 |
| 平台兼容 | tflite-runtime (aarch64) / tensorflow.lite (x86) |

### 23. NanoTrack 目标追踪 (nano_tracker)

| 功能 | 说明 |
|------|------|
| NanoTrack ONNX | cv2.TrackerNano 轻量级追踪 |
| PID 跟踪控制 | 角速度居中 + 线速度距离 PID |
| 状态机 | IDLE → TRACKING → LOST 三态 |
| 事件驱动 ROI | 通过 NanoTrackStartEvent(bbox) 指定目标 |
| 自动跟随 | auto_follow 模式发布 ChassisMoveEvent |

### 24. QR 码检测 (qr_detector)

| 功能 | 说明 |
|------|------|
| OpenCV QRCodeDetector | 零额外依赖，内置解码 |
| pyzbar 回退 | 自动回退到 pyzbar 库 |
| 去重机制 | 冷却期内相同数据不重复发布 |
| 帧率限制 | 可配置 max_fps 控制 CPU 使用 |
| 归一化坐标 | 检测位置归一化到 0-1 范围 |

### 25. 仰卧起坐计数 (situp_counter)

| 功能 | 说明 |
|------|------|
| MoveNet TFLite 推理 | 17 关键点人体姿态估计，支持 aarch64 |
| cos角度阈值状态机 | 肩-髋-膝角度计算，DOWN→UP 状态转换计数 |
| 3帧去抖 | ≥3 帧连续判定状态转换，降低误报 |
| 人体朝向检测 | 初始化阶段自动检测左/右朝向 |
| 60秒倒计时 | 可配置运动时长，TTS 播报鼓励 |
| MQTT 上报 | SitupSessionEndEvent → MQTT 健身数据上报 |
| 运动引擎基类 | ExerciseEngine ABC 预留俯卧撑/深蹲等扩展 |

---

## 二、核心框架

### EventBus 事件总线

| 功能 | 说明 |
|------|------|
| 类型安全发布-订阅 | 基于 Python dataclass 事件类型 |
| 事件继承 | 订阅父类自动接收子类事件 |
| UUID 追踪 | 每个事件唯一 ID |
| 时间戳 | 自动记录发布时间 |
| 来源标记 | source 字段标识发布者 |

### StateStore 状态存储

| 功能 | 说明 |
|------|------|
| 线程安全键值 | RLock 同步 |
| 观察者回调 | 状态变更通知 |
| 轻量数据 | 仅存布尔/数值/字符串 |

### DataBuffer 数据缓冲

| 功能 | 说明 |
|------|------|
| 重型数据生命周期 | CREATED→AVAILABLE→RELEASED |
| 显式释放 | 必须调用 release() 防止泄漏 |
| 元数据关联 | 附带来源、格式等信息 |
| 时间清理 | 超时自动回收 |

### StreamChannel 流通道

| 功能 | 说明 |
|------|------|
| 每订阅者独立队列 | 隔离慢消费者 |
| 满溢丢弃 | 队列满时丢弃最旧帧 |
| 后台工作线程 | 异步分发 |

### HAL 硬件抽象

| 设备 | Windows | Linux |
|------|---------|-------|
| 摄像头 | OpenCV DirectShow | picamera2 + OpenCV |
| 麦克风 | PyAudio | ALSA + PyAudio |
| 扬声器 | PyAudio | ALSA |
| 电机驱动 | COM 串口 | /dev/rrc 串口, 小狗自动探测 /dev/ttyUSB0~2 |
| LiDAR | 模拟器 | USB 串口 |

### WorkflowEngine 工作流引擎

> 核心任务编排引擎, 基于 DAG (有向无环图) 定义多模块工作流。  
> 配置: `config/workflows.json`, 由 MainController 直接管理 (非子模块)。

| 功能 | 说明 |
|------|------|
| DAG 工作流定义 | 有向无环图定义步骤依赖, 拓扑排序执行 |
| 6 种步骤类型 | publish_event / wait_event / check_state / module_action / delay / tts_notify |
| 8 个预设工作流 | 覆盖跟随/避障/急停/巡线/追踪/语音/自检等场景 |
| 语音触发 | 中文关键词匹配自动触发对应工作流 (经 llm_agent 关键词匹配器) |
| 单工作流模式 | 同一时刻仅允许一个工作流运行, 保障硬件安全 |
| 实时状态追踪 | 步骤级事件推送 + StateStore 状态同步 |
| 环检测 | 注册时校验 DAG 无环, 防止死循环 |
| 线程安全 | Lock 互斥 + Event 信号, 支持安全中止 |

#### 步骤类型

| 类型 | 说明 | 关键参数 |
|------|------|----------|
| `publish_event` | 向 EventBus 发布事件 | event_type, params |
| `wait_event` | 等待指定事件到达 | event_type, filter, timeout |
| `check_state` | 校验 StateStore 键值 | key, expect, on_fail, fail_message |
| `module_action` | 调用子模块方法 | module, action (start/stop/reload) |
| `delay` | 延时等待 | duration (秒) |
| `tts_notify` | 语音播报通知 | text |

#### 预设工作流

| ID | 名称 | 说明 | 语音触发词 |
|----|------|------|------------|
| `follow_person` | 人员跟随 | 启动摄像头和YOLO检测, 跟随人员 | "跟着我", "跟随" |
| `stop_follow` | 停止跟随 | 停止人员跟随 | "别跟了", "停止跟随" |
| `obstacle_avoid` | 避障模式 | 启用 LiDAR 避障 | "打开避障", "避障模式" |
| `emergency_stop` | 紧急停止 | 紧急制动所有运动 | "紧急停止" |
| `object_tracking` | 目标追踪 | 启动颜色目标追踪 | "追踪", "跟踪颜色" |
| `line_following` | 巡线模式 | 启动巡线 | "巡线", "沿线走" |
| `self_check` | 系统自检 | 硬件自检 | "系统自检" |
| `voice_interaction` | 语音交互 | 启动语音交互会话 | "开始对话" |

#### 工作流事件

| 事件类 | 触发时机 | 关键字段 |
|--------|----------|----------|
| `WorkflowExecuteRequestEvent` | 外部请求执行工作流 | workflow_id |
| `WorkflowAbortRequestEvent` | 外部请求中止工作流 | - |
| `WorkflowStartedEvent` | 工作流开始 | workflow_id, workflow_name, total_steps, trigger |
| `WorkflowStepEvent` | 步骤状态变更 | step_id, step_type, step_index, status, detail, elapsed_ms |
| `WorkflowCompletedEvent` | 工作流完成 | total_elapsed_ms, steps_completed, steps_total |
| `WorkflowErrorEvent` | 步骤执行失败 | step_id, error_type, message |
| `WorkflowAbortedEvent` | 工作流被中止 | reason, aborted_at_step |

#### 工作流状态键

| 键 | 类型 | 说明 |
|----|------|------|
| `workflow.initialized` | bool | 引擎是否已初始化 |
| `workflow.running` | bool | 是否有工作流在运行 |
| `workflow.current_id` | str | 当前工作流 ID |
| `workflow.current_name` | str | 当前工作流名称 |
| `workflow.current_step` | str | 当前执行步骤 ID |
| `workflow.status` | str | IDLE/RUNNING/COMPLETED/FAILED/ABORTED |
| `workflow.steps_completed` | int | 已完成步骤数 |
| `workflow.steps_total` | int | 总步骤数 |
| `workflow.registered_count` | int | 已注册工作流数量 |
| `workflow.execution_count` | int | 累计执行次数 |

#### 工作流配置格式

`config/workflows.json`:

```json
{
  "_meta": { "version": "1.0.0", "description": "预设工作流定义" },
  "workflows": [
    {
      "id": "follow_person",
      "name": "人员跟随",
      "description": "启动摄像头和YOLO检测, 跟随人员",
      "trigger": "跟着我",
      "category": "behavior",
      "steps": [
        { "id": "check_camera", "type": "check_state", "key": "hal.camera.available", "expect": true, "on_fail": "abort" },
        { "id": "notify", "type": "tts_notify", "text": "好的, 我来跟着你", "depends_on": ["check_camera"] },
        { "id": "start", "type": "publish_event", "event_type": "FollowStartEvent", "depends_on": ["notify"] }
      ]
    }
  ]
}
```

**category 取值**: `behavior` / `navigation` / `vision` / `interaction` / `system` / `safety`

---

## 三、嵌入式监控系统 (MonitorAPI)

> 内嵌于机器人端的实时监控服务，通过 FastAPI + WebSocket 提供。  
> 配置: `config/system.json` → `monitor.enabled = true`, 默认端口 `9090`

### REST 端点 (26 个)

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/status` | 系统综合状态快照（事件/状态/缓冲/流/性能） |
| GET | `/api/states` | StateStore 全部键值对 |
| GET | `/api/events` | 事件历史（最近 50 条） |
| GET | `/api/subscribers` | 事件订阅关系映射（事件类型 → 处理器列表） |
| GET | `/api/databuffer` | DataBuffer 状态（前 50 项 + 元数据） |
| GET | `/api/streams` | StreamChannel 统计（运行状态、订阅者数） |
| GET | `/api/performance` | 系统性能指标（CPU、内存、运行时长, 需 psutil） |
| GET | `/api/modules` | 子模块列表（运行状态、类名、已禁用模块） |
| GET | `/api/event_types` | 事件类型自省（字段名/类型/默认值、是否有订阅者） |
| GET | `/api/hal` | HAL 设备状态（摄像头/麦克风/扬声器/电机/LiDAR） |
| GET | `/api/event_flow` | 事件拓扑图数据（modules/events/edges, 用于 SVG 可视化） |
| GET | `/api/configs` | 已加载的配置文件列表 |
| GET | `/api/models` | 已注册的模型信息 |
| GET | `/api/subscribers_by_module` | 按模块分组的订阅关系 |
| GET | `/api/event_statistics` | 事件统计数据（计数、类型分布、错误率） |
| GET | `/api/export/events` | 导出事件历史为 JSON 文件 |
| GET | `/api/export/state` | 导出状态键值对为 JSON 文件 |
| GET | `/api/workflows` | 工作流列表（全部已注册工作流） |
| GET | `/api/workflows/{id}` | 工作流详情（含完整步骤定义） |
| GET | `/api/workflows/running` | 当前运行中工作流状态（workflow_id, status, steps, log） |
| GET | `/` | Web 控制面板入口 (index.html) |
| POST | `/api/event` | 发布事件到 EventBus（`{event_type, params}`） |
| POST | `/api/module/{action}/{name}` | 子模块控制（action: `start` / `stop` / `reload`） |
| POST | `/api/workflows/{id}/execute` | 执行指定工作流 |
| POST | `/api/workflows/abort` | 中止当前运行中的工作流 |
| POST | `/api/system/shutdown` | 系统优雅关闭（需 API Key 认证） |

### WebSocket 端点 (2 个)

| 路径 | 方向 | 说明 |
|------|------|------|
| `/ws` | 双向 | 主监控通道: 服务端推送 `system_data`(周期) + `event`(实时) + `ping`(心跳); 客户端发送 `pong` / `publish_event` / `module_action` / `workflow_execute` / `workflow_abort` 命令 |
| `/ws/fitness` | 双向 | 健身通道：推送 `fitness_update` / `ack` / `nak`；客户端发送 `start_exercise` / `stop_exercise` |

### 嵌入式 Web 控制面板 (8 页)

| 页面 | 功能 |
|------|------|
| 仪表盘 (Dashboard) | 4 列指标卡片 (事件类型/处理器/状态键/DataBuffer)、CPU/内存进度条、StreamChannel 列表、最近 15 条事件、运行时长 HH:MM:SS、侧边栏平台类型显示 |
| 事件流 (Events) | 实时事件流 (前端保留 500 条)、按事件类型过滤、自动滚动开关、右侧订阅关系可视化 (事件->处理器链)、**事件详情检查器** (点击事件弹出完整详情模态框, 支持复制数据/以模板重新发布)、**事件拓扑图** (SVG 模块-事件流向图, 模块节点按状态着色, Bezier 曲线连接) |
| 数据管线 (Pipeline) | StreamChannel 卡片 (运行状态/订阅者数/每订阅者队列填充率进度条, 颜色编码: <=50%正常/50-80%警告/>80%危险)、DataBuffer 条目 (ID/状态/元数据标签) |
| 状态 (States) | StateStore 全部键值对, 按键名字母排序, 搜索过滤框 |
| 模块 (Modules) | 模块卡片网格 (名称/运行状态/类名)、启动/停止/重载按钮、已禁用模块灰色标注 |
| 控制 (Control) | D-Pad 五键方向盘 + 速度滑杆 (0.1~0.6 m/s, 持久化 localStorage)、外设控制 (蜂鸣器/LED/RGB)、6 条快捷指令 (紧急停止/跟随/追踪)、**增强动态事件发布表单** (分类分组 optgroup + 实时搜索过滤 + 字段描述/范围校验/必填标记, bool->复选框, float/int->范围数字输入, list/dict->JSON 文本框) |
| 硬件 (Hardware) | 5 个设备卡片 (摄像头/麦克风/扬声器/电机驱动/LiDAR), 在线/离线状态指示, 在线设备显示全部属性 |
| 工作流 (Workflow) | 工作流列表浏览 (ID/名称/分类/触发词)、**DAG 可视化** (拓扑排序分层布局, SVG 渲染步骤节点, 按类型着色: 蓝=publish_event, 琥珀=wait_event, 绿=check_state, 紫=module_action, 灰=delay, 粉=tts_notify, 箭头连接依赖)、一键执行/中止工作流、运行状态实时追踪 |

### 关键技术特性

| 特性 | 说明 |
|------|------|
| **实时非轮询广播** | EventBus 事件触发时即时推送到所有 WebSocket 客户端，通过 asyncio.run_coroutine_threadsafe() 跨线程安全调用 |
| **事件类型自省** | 自动扫描 Event.__subclasses__() 提取 dataclass 字段定义 (name/type/default)，前端据此动态生成事件发布表单 |
| **动态表单生成** | 前端根据自省数据渲染不同控件: bool->复选框, int/float->数字输入, list/dict->JSON 文本框, str->文本输入 |
| **队列填充率可视化** | StreamChannel 每个订阅者独立显示 queue_size/max_size 进度条，颜色编码预警 |
| **Handler 归属追踪** | 每条事件记录附带 handlers 列表 (哪些处理器订阅了此事件) |
| **连接管理** | 主通道/健身通道客户端独立跟踪，线程安全锁保护，服务停止时 code 1001 优雅关闭 |
| **健身 WS 命令** | /ws/fitness 客户端可发送 start_exercise/stop_exercise 命令，触发 SitupStartEvent/SitupStopEvent |
| **事件拓扑图** | GET /api/event_flow 返回 modules/events/edges 拓扑数据, 前端 renderEventFlowGraph() 绘制 SVG: 模块节点按运行状态着色 (绿=running, 蓝=core, 灰=unknown), Bezier 曲线标注事件类型 |
| **事件详情检查器** | 点击事件流中任意事件弹出模态框, 显示完整字段 (type/source/timestamp/event_id/handlers/自定义字段), 支持一键复制 JSON 数据、以模板重新发布到控制面板表单 |
| **增强动态表单** | 事件类型按 10+ 分类分组 (lifecycle/hardware/ai/workflow/behavior 等) 显示为 optgroup, 支持实时搜索过滤; 字段附带描述/范围提示/必填标记; 范围校验 (speed -1~1, angle -180~180, duration 0~300) |
| **工作流面板** | 浏览/可视化/执行/中止工作流; DAG 拓扑分层布局 SVG, 步骤节点按类型着色; 支持 REST + WebSocket 双通道控制 |
| **工作流 WS 命令** | /ws 客户端发送 `{"command":"workflow_execute","workflow_id":"..."}` 或 `{"command":"workflow_abort"}` 触发工作流执行/中止 |

### 访问方式

```
http://<robot-ip>:9090
```

### 故障排查

| 问题 | 检查方法 | 解决方案 |
|------|---------|---------|
| 前端页面空白 | 浏览器 F12 Console | 检查 JS 加载路径，确认 `src/web/` 目录存在 |
| WebSocket 连接失败 | 浏览器 Network 面板查看 WS | 确认端口 9090 开放，防火墙: `sudo ufw allow 9090` |
| WebSocket 频繁断线 | 观察右上角重连次数 | 检查网络延迟 (`ping robot`)，增大 `ws_ping_interval` |
| POST 返回 401 | 检查 Authorization 头 | 配置 `monitor.api_key` 或设为 `null` 禁用认证 |
| POST 返回 429 | 请求过于频繁 | 降低请求频率或增大 `monitor.rate_limit` |
| CPU/内存显示 -% | psutil 未安装 | `pip install psutil` |
| 事件类型列表为空 | 检查子模块是否已加载 | 确认 `submodules.json` 中模块已启用 |
| 模块控制无响应 | 检查模块 start/stop 方法 | 查看终端日志确认模块实现了 start()/stop() |

---

## 四、后端 API (FastAPI)

### 端点总表 (29 个)

| 模块 | 方法 | 路径 | 说明 |
|------|------|------|------|
| **认证** | POST | /api/auth/register | 用户注册 |
| | POST | /api/auth/login | 用户登录 |
| | POST | /api/auth/refresh | 刷新令牌 |
| | GET | /api/auth/me | 当前用户信息 |
| **设备** | GET | /api/devices/ | 设备列表 |
| | GET | /api/devices/{id} | 设备详情 |
| | POST | /api/devices/register | 注册设备 |
| | PUT | /api/devices/{id} | 更新设备 |
| | DELETE | /api/devices/{id} | 删除设备 |
| | GET | /api/devices/{id}/status | 设备状态 |
| **控制** | POST | /api/control/{id}/command | 发送指令 |
| | POST | /api/control/{id}/stop | 紧急停止 |
| **地图** | GET | /api/maps/ | 地图列表 |
| | GET | /api/maps/{id} | 地图详情 |
| | GET | /api/maps/{id}/image | 地图图片 |
| | POST | /api/maps/{id}/start | 开始建图 |
| | POST | /api/maps/{id}/stop | 停止建图 |
| | DELETE | /api/maps/{id} | 删除地图 |
| **分析** | GET | /api/analytics/telemetry | 遥测查询 |
| | GET | /api/analytics/summary/{id} | 设备统计 |
| | DELETE | /api/analytics/cleanup | 清理旧数据 |
| **对话** | POST | /api/conversation/chat | 文字对话 |
| | POST | /api/conversation/voice/upload | 语音上传 |
| | GET | /api/conversation/history | 对话历史 |
| | DELETE | /api/conversation/history | 清除历史 |
| **系统** | GET | /api/health | 健康检查 |
| | GET | /api/system/status | 系统状态 |
| | GET | /api/system/config | 系统配置 |
| | PUT | /api/system/config | 更新配置 |

### WebSocket 端点 (3 个)

| 路径 | 方向 | 说明 |
|------|------|------|
| /ws/stream/{device_id} | 机器人→后端 | LiDAR 扫描数据 (msgpack) |
| /ws/monitor/{device_id} | 后端→前端 | 实时地图广播 (zlib) |
| /ws/conversation/{device_id} | 双向 | 实时对话 (JSON) |

### 数据模型 (5 张表)

| 表 | 说明 |
|------|------|
| User | 用户账户 (username, password_hash, role) |
| Device | 设备注册 (device_id, platform_type, is_online) |
| TelemetryRecord | 遥测记录 (battery, cpu_temp, imu_data) |
| Map | 栅格地图 (resolution, grid_data) |
| ConversationMessage | 对话历史 (role, content) |

---

## 五、前端控制台 (Vue 3)

### 页面 (8 个)

| 页面 | 路由 | 功能 |
|------|------|------|
| 登录 | /login | JWT 认证登录 |
| 仪表盘 | /dashboard | 设备总览、在线统计、系统状态、快捷操作 |
| 设备列表 | /devices | 设备管理 (注册/编辑/删除) |
| 设备详情 | /devices/:id | 实时遥测 (WebSocket)、运动控制、外设控制 |
| 地图管理 | /map | SLAM 地图可视化、建图控制、已保存地图 |
| 智能对话 | /conversation | 文字/语音对话、动作执行反馈、TTS 播放 |
| 系统设置 | /settings | MQTT 状态、LLM 配置、用户管理 |
| 404 | /* | 未知路由兜底 |

### 组件

| 组件 | 功能 |
|------|------|
| NavSidebar | 侧边导航菜单 |
| ControlPad | 虚拟摇杆控制面板 |

### 技术栈

- Vue 3.5 + Composition API
- Element Plus UI 组件库
- Pinia 状态管理
- Axios + JWT 拦截器
- Vite 构建
- Web Audio API (语音录制)
- SpeechSynthesis API (TTS 播放)

---

## 六、配置文件索引 (28+ JSON)

| 文件 | 模块 | 关键配置 |
|------|------|----------|
| system.json | 系统 | 平台类型 (0/1/2)、监控服务、日志级别 |
| hal.json | HAL | 设备路径、检测模式 |
| submodules.json | 主控 | 22 个子模块启停配置（全部 enabled，10 个自启动 / 12 个事件触发） |
| controller.json | 底盘 | 轮距、轴距、最大速度 |
| controller_quadruped.json | 四足 | 四足运动学参数 |
| calibration.json | 校准 | 校准参数 |
| servo_deviation.json | 舵机 | 零位偏差 |
| teleop.json | 遥控 | 按键映射、速度档位 |
| navigation.json | 导航 | A*/DWA 参数 |
| slam.json | SLAM | 分辨率、栅格大小 |
| lidar_controller.json | LiDAR | PID 参数、距离阈值 |
| perception_fusion.json | 融合 | 卡尔曼噪声参数 |
| object_tracking.json | 追踪 | 颜色阈值 |
| line_following.json | 巡线 | ROI 区域、颜色范围 |
| person_follower.json | 跟随 | 跟随距离、速度限制 |
| hand_gesture.json | 手势 | 手势→动作映射 |
| llm_agent.json | Agent | 指令映射、模式选择 |
| llm_service.json | LLM | Provider 配置、模型选择 |
| voice_recognition.json | ASR | Provider、语言、灵敏度 |
| text_to_speech.json | TTS | 引擎、语音、语速 |
| wakeup_word.json | 唤醒 | 方法、灵敏度 |
| mqtt_client.json | MQTT | Broker、Topic 前缀、QoS |
| ws_streamer.json | WS | 服务器地址、重连间隔 |
| interaction_manager.json | 交互 | 超时、多轮参数 |
| fall_detection.json | 跌倒 | 置信度阈值、跌倒高度阈值、报警时长 |
| nano_tracker.json | 追踪 | PID 参数、丢失帧数、速度限制 |
| qr_detector.json | QR码 | 检测帧率、去重冷却时间 |
| situp_counter.json | 仰卧起坐 | 角度阈值、去抖帧数、倒计时时长 |
| models.json | 模型 | 模型注册表 |
| prompts/ | LLM | Jinja2 提示词模板目录 |
| knowledge/ | LLM | RAG 知识库文档目录 |

---

## 七、部署支持

| 方式 | 说明 |
|------|------|
| Docker Compose | 后端 + Mosquitto + Nginx 一键部署 |
| systemd 服务 | 树莓派开机自启 |
| install.sh 脚本 | 一键安装 (udev + 依赖 + systemd) |
| uv sync | Python 依赖管理 |
| npm run build | 前端构建 |

---

## 八、已迁移/废弃功能追踪

| 功能 | 状态 | 说明 |
|------|------|------|
| QR 码检测 | ✅ 已迁移 (v1.3.0) | `qr_detector` 子模块 |
| 跌倒检测 | ✅ 已迁移 (v1.3.0) | `fall_detection` 子模块 (MoveNet TFLite, aarch64 兼容) |
| NanoTrack 追踪 | ✅ 已迁移 (v1.3.0) | `nano_tracker` 子模块 |
| 自动驾驶/车道检测 | 🔮 后续版本 | 需集成 LiDAR + 视觉融合 |
| 多机器人编队 | 🔮 后续版本 | 需多机通信协议 |
| Track Anything | ❌ 不可行 | SAM 模型算力不足 |
| PuppyFit 后端 | ❌ 已淘汰 | 被 `situp_counter` ExerciseEngine 替代 |
| 人脸识别 | ❌ 搁置 | 隐私合规风险 |

---

## 九、v1.15–v1.25 新增功能总览

### 9.1 前端全面重构 (v1.18–v1.20)

| 功能 | 说明 |
|------|------|
| UniApp 迁移 | Vue3 + TypeScript + TMUI 3.2 跨平台架构 (H5/App) |
| 8 页面 + 5 TabBar | 首页/登录/注册/设备/地图/对话/健身/设置 |
| 桌面端响应式 | ≥768px 侧边栏导航 + 多列网格布局 |
| TMUI 组件库 | 全页面迁移至 tm-input/tm-button/tm-sheet/tm-tabs |
| 触摸摇杆 | ControlPad 组件替代桌面 D-pad |
| WebSocket 封装 | 自动重连/ping-pong/多通道 |
| Pinia 状态管理 | auth + device + system 全局 store |
| 路由守卫 | 未登录自动跳转 + 角色权限控制 |

### 9.2 管理后台与教师端 (v1.21)

| 功能 | 说明 |
|------|------|
| 管理后台 API | 19 个端点：仪表盘/用户/教师/班级/学生 CRUD/运动项目/日志 |
| 教师端 API | 5 个端点：学生列表/运动项目/任务发布/管理/统计 |
| 成就系统 | 8 条预定义规则 (首次运动/连续打卡/累计次数/单项精通) |
| 三角色 RBAC | viewer / teacher / admin 完整权限体系 |
| 前端 10 页面 | admin/* 6 页 + teacher/* 4 页 |

### 9.3 数据持久化 (v1.22)

| 功能 | 说明 |
|------|------|
| 对话历史 DB | localStorage → SQLite 写穿模式 (内存缓存 + 持久化) |
| 会话管理 API | 列表/分页/删除 REST 端点 |
| 用户隔离 | JWT user_id 关联对话归属 |

### 9.4 后端接口完善 (v1.23)

| 功能 | 说明 |
|------|------|
| GET /api/system/performance | CPU/内存/磁盘/运行时间 (psutil) |
| GET /api/system/modules | 已加载路由模块列表 |
| GET /api/system/hal | 设备在线状态 + 遥测数据 |
| POST /api/system/shutdown | admin-only 优雅关机 |

### 9.5 安全审计修复 (v1.24)

| 修复 | 严重度 | 说明 |
|------|--------|------|
| 登录响应格式 | CRITICAL | 返回扁平化 token+user 数据 |
| 注册权限提升 | CRITICAL | 移除 role 参数，强制 viewer |
| 对话端点认证 | CRITICAL | 全部端点加 JWT 认证 |
| WebSocket 广播 | HIGH | 新增 /ws 和 /ws/fitness 端点 |
| 前端错误处理 | MEDIUM | admin/teacher 9 页面补充用户提示 |
| 旧版前端清理 | MEDIUM | 删除 src/web/ 遗留文件 |

### 9.6 核心代码审计修复 (v1.25)

| 修复 | 严重度 | 说明 |
|------|--------|------|
| ConfigManager 单例锁 | CRITICAL | `__init__` 双重检查锁竞态修复 |
| 串口帧长度上限 | CRITICAL | 200 字节限制防畸形包 OOM |
| 音频异常记录 | CRITICAL | 6 处静默 except 改为 logger.warning |
| 视频通道清理 | CRITICAL | 3 子模块 shutdown 始终尝试 unsubscribe |
| 串口写入保护 | HIGH | serial.write 异常处理防断连崩溃 |
| 融合线程超时 | HIGH | join 超时增加警告日志 |

### 9.7 其他增强 (v1.15–v1.17)

| 功能 | 版本 | 说明 |
|------|------|------|
| COS 默认下载源 | v1.15.0 | 国内加速，原始源回退 |
| 上传去重 | v1.15.2 | HEAD 检查跳过已存在文件 |
| 模型容错 | v1.16.0 | 启动时自动检测缺失模型 + 降级运行 |
| 预制动作系统 | v1.17.0 | 11 种命名动作 + 平台感知分发 |
| 子模块审计 | v1.17.1 | 7 模块日志统一 + 线程安全修复 |
| 架构图重绘 | v1.17.2–v1.17.3 | 6 张新图 + 全量字体修复 |

### 9.8 CLI 新增参数

| 参数 | 版本 | 说明 |
|------|------|------|
| `--upload` | v1.15.1 | 上传模型到腾讯云 COS |
| `--secret-id` / `--secret-key` | v1.15.0 | COS 协作者 CLI 认证 |
| `--prefer-original` | v1.15.0 | 跳过 COS，使用原始下载源 |
| `--debug` | v1.28.1 | 调试模式：自动启用 Monitor 监控服务 |

---

## 十、版本路线图

| 版本 | 日期 | 里程碑 | 状态 |
|------|------|--------|------|
| v0.1.0 | 2025/12/14 | 项目初始化、基础目录结构 | ✅ 已完成 |
| v0.5.0 | 2026/02/05 | 底盘控制完成、Streamlit→FastAPI 监控迁移 | ✅ 已完成 |
| v1.0.0 | 2026/03/19 | 双平台集成、语义升级、文档全面修订 | ✅ 已完成 |
| v1.2.0 | 2026/03/19 | 预制指令、错误推送、语音对话、校准系统 | ✅ 已完成 |
| v1.3.0 | 2026/03/19 | 安全加固、代码质量、跌倒检测/QR码/NanoTrack 迁移 | ✅ 已完成 |
| v1.4.0 | 2026/03/19 | 健身交互系统 (仰卧起坐计数 + 运动框架) | ✅ 已完成 |
| v1.5.0 | 2025/07/15 | LLM 服务统一化、离线管线默认 | ✅ 已完成 |
| v1.5.2 | 2026/03/20 | `--init` 首次初始化模式 + 模型下载 | ✅ 已完成 |
| v1.6.0 | 2026/03/20 | `--test` 硬件功能测试模式 | ✅ 已完成 |
| v1.7.0 | 2026/03/20 | Monitor 系统扩展 + 前端全面重设计 (7 页) | ✅ 已完成 |
| v1.7.1 | 2026/03/20 | TTS 音频通道修复、小狗串口自动探测 | ✅ 已完成 |
| v1.7.2 | 2026/03/20 | 唤醒词 TTS 反馈 ("我在听") | ✅ 已完成 |
| v1.15.0 | 2026/03/21 | COS 默认下载源 + 认证增强 | ✅ 已完成 |
| v1.16.0 | 2026/03/22 | 模型容错 + 核心事件接入 + 预制动作系统 | ✅ 已完成 |
| v1.17.0 | 2026/03/21 | 子模块全面审计 + 架构图重绘 + 文档归档 | ✅ 已完成 |
| v1.18.0 | 2026/03/21 | 前端迁移至 UniApp + TMUI 3.2 跨平台适配 | ✅ 已完成 |
| v1.19.0 | 2026/03/21 | TMUI 组件库集成 + 全页面迁移 | ✅ 已完成 |
| v1.20.0 | 2026/03/21 | 注册/登录增强 + 桌面端响应式适配 | ✅ 已完成 |
| v1.21.0 | 2026/03/21 | 管理后台/教师端/成就系统 - 三角色全功能 | ✅ 已完成 |
| v1.22.0 | 2026/03/21 | 对话历史数据库持久化 (localStorage→SQLite) | ✅ 已完成 |
| v1.23.0 | 2026/03/21 | 后端接口完善 - 系统监控端点 | ✅ 已完成 |
| v1.24.0 | 2026/03/21 | 全面安全审计修复 - 认证/授权/WebSocket | ✅ 已完成 |
| v1.25.0 | 2026/03/21 | src/核心代码审计修复 - 线程安全/资源泄漏 | ✅ 已完成 |
