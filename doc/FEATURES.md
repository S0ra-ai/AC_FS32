# AC_FS32 完整功能列表

> **版本**: v1.2.1  
> **更新**: 2026/03/19  
> **说明**: 本文档详尽列举系统全部功能模块、API 端点、配置项

---

## 一、机器人端 — 子模块 (25 个)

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

### 15. 唤醒词 (wakeup_word)

| 功能 | 说明 |
|------|------|
| 软件 VAD | 能量检测 + 语音活动检测 |
| WonderEcho Pro | 硬件唤醒词模块 |
| 灵敏度可调 | 配置文件调节 |
| 噪声抑制 | 环境噪声过滤 |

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
| 电机驱动 | COM 串口 | /dev/rrc 串口 |
| LiDAR | 模拟器 | USB 串口 |

---

## 三、后端 API (FastAPI)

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

## 四、前端控制台 (Vue 3)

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

## 五、配置文件索引 (26+ JSON)

| 文件 | 模块 | 关键配置 |
|------|------|----------|
| system.json | 系统 | 平台类型 (0/1/2)、监控服务、日志级别 |
| hal.json | HAL | 设备路径、检测模式 |
| submodules.json | 主控 | 25 个子模块启停配置 |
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

## 六、部署支持

| 方式 | 说明 |
|------|------|
| Docker Compose | 后端 + Mosquitto + Nginx 一键部署 |
| systemd 服务 | 树莓派开机自启 |
| install.sh 脚本 | 一键安装 (udev + 依赖 + systemd) |
| uv sync | Python 依赖管理 |
| npm run build | 前端构建 |

---

## 七、bak/ 未迁移功能

| 功能 | 评估 |
|------|------|
| QR 码检测 | ⭐ 有价值，计划 v1.3.0 迁移 |
| 自动驾驶/车道检测 | ⭐ 有价值，计划 v1.3.0 迁移 |
| 多机器人编队 | 后续版本 (需多机通信协议) |
| 跌倒检测 | 需 MediaPipe Pose (aarch64 不可用) |
| Track Anything | 需 SAM 模型 (算力不足) |
| PuppyFit 后端 | 已淘汰业务 |
| 人脸识别 | 隐私合规风险 |
