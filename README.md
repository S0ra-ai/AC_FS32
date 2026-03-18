# AC_FS32 - 智能机器人控制系统

基于事件驱动架构的模块化机器人控制系统，运行在树莓派/Linux 或 Windows 开发机上。

---

## 快速开始

### 1. 环境准备

**系统要求**：Python 3.10+

```bash
# 克隆项目
git clone <repo-url> && cd AC_FS32

# 安装依赖
uv sync
```

> **Windows 开发环境**：PyAudio 可能需要手动安装，可从 [非官方预编译包](https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio) 下载 `.whl` 安装。  
> **树莓派**：确保已启用串口 (`/dev/rrc`)、摄像头、ALSA 音频。

### 2. 启动系统

```bash
cd AC_FS32
python src/main.py
```

启动后系统会依次完成：
1. 初始化核心组件（EventBus、StateStore、DataBuffer、StreamChannel）
2. 初始化 Logger
3. 加载配置（ConfigManager）
4. 检测并设置硬件（HAL：摄像头、麦克风、扬声器、电机驱动）
5. 加载子模块（根据 `config/submodules.json` 配置）
6. 启动监控服务（如已启用）
7. 进入主事件循环

按 `Ctrl+C` 安全退出。

### 3. 配置说明

所有配置文件位于 `config/` 目录，JSON 格式。

| 配置文件 | 说明 |
|----------|------|
| `system.json` | 系统级配置：平台类型、监控服务、日志、硬件开关 |
| `submodules.json` | 子模块注册与启停控制 |
| `chassis.json` | 底盘参数（轮距、最大速度、舵机等） |
| `hal.json` | HAL 设备配置（串口、摄像头参数） |
| `voice_recognition.json` | 语音识别配置 |
| `wakeup_word.json` | 唤醒词检测配置 |
| `text_to_speech.json` | 语音合成配置 |
| `object_tracking.json` | 颜色追踪配置 |
| `line_following.json` | 巡线配置 |
| `yolo_detector.json` | YOLO 检测配置 |
| `hand_gesture.json` | 手势识别配置 |
| `lidar_controller.json` | LiDAR 控制配置 |
| `slam.json` | SLAM 配置 |
| `navigation.json` | 导航配置 |
| `llm_agent.json` | LLM Agent 配置（动作注册表） |
| `llm_service.json` | LLM Provider 管理配置 |
| `calibration.json` | 校准配置 |
| `teleop.json` | 遥控配置 |
| `perception_fusion.json` | 感知融合配置 |
| `cloud_api.json` | 云端 API 密钥（gitignored） |

**启用/禁用子模块**：编辑 `config/submodules.json`，设置模块的 `enabled` 字段：

```json
{
  "enabled_modules": ["logger", "controller"],
  "modules": {
    "controller": {
      "enabled": true,
      "auto_start": false,
      "class_name": "ChassisController",
      "config_file": "chassis.json"
    }
  }
}
```

**切换运行平台**：编辑 `config/system.json` 中的 `platform.type` 字段：

| 值 | 平台 | 说明 |
|----|------|------|
| 0 | 测试平台 | Windows 开发环境，跳过电机驱动初始化 |
| 1 | 小车 | Ackermann 底盘，串口连接 STM32 |
| 2 | 小狗 | 四足机器人，串口连接 STM32 |

```json
{
  "platform": {
    "type": 0
  }
}
```

### 4. 监控面板

系统内置 Web 监控面板（FastAPI + WebSocket），**无需额外安装前端工具**。

**启用方法**：确保 `config/system.json` 中配置：

```json
{
  "monitor": {
    "enabled": true,
    "host": "0.0.0.0",
    "port": 9090,
    "update_interval": 0.5
  }
}
```

系统启动后浏览器访问 **http://\<设备IP\>:9090** 即可使用。

- `host`: 绑定地址。`127.0.0.1` 仅本机访问，`0.0.0.0` 允许局域网访问
- `port`: 监控服务端口
- `update_interval`: WebSocket 数据推送间隔（秒）

**监控面板功能**：

| 面板 | 说明 |
|------|------|
| 概览 | 事件统计、流通道状态、最近事件 |
| 事件监控 | 订阅关系图、事件历史详情 |
| 系统状态 | 所有 StateStore 键值，支持搜索过滤 |
| 流通道 | StreamChannel 订阅者、队列、运行状态 |
| 控制面板 | 底盘方向控制、外设控制、自定义事件发布 |

### 5. 运行测试脚本

测试脚本位于 `src/sub/test/`，用于验证硬件和模块功能：

```bash
# 底盘动作验证（14 步，每步间隔 5 秒）
python src/sub/test/test_chassis_actions.py

# 外设验证（蜂鸣器、LED、RGB、OLED、传感器）
python src/sub/test/test_peripherals.py
```

> **注意**：测试脚本需要连接实体硬件（电机驱动板），在纯软件环境下部分测试会跳过。

### 6. 常见问题

| 问题 | 解决方案 |
|------|----------|
| `ModuleNotFoundError: No module named 'fastapi'` | `pip install fastapi uvicorn` |
| `ModuleNotFoundError: No module named 'pyaudio'` | Linux: `sudo apt install portaudio19-dev && pip install pyaudio` |
| 监控面板无法访问 | 检查 `config/system.json` 中 `monitor.enabled` 是否为 `true`，`host` 是否为 `0.0.0.0` |
| 串口连接失败 | 检查 `/dev/rrc` 权限：`sudo chmod 666 /dev/rrc`，或将用户加入 `dialout` 组 |
| 子模块未加载 | 检查 `config/submodules.json` 中对应模块的 `enabled` 是否为 `true` |

### 7. Docker 部署

#### 快速开始
```bash
# 构建镜像
docker compose build

# 启动服务
docker compose up -d

# 查看日志
docker compose logs -f

# 停止服务
docker compose down
```

#### 配置说明
- `config/` — 配置文件目录（只读挂载）
- `logs/` — 日志输出目录
- `src/model/` — AI 模型文件（卷挂载，不打入镜像）
- `config/cloud_api.json` — 云服务 API 密钥（不提交 Git）

#### 设备映射
| 设备 | 路径 | 用途 |
|------|------|------|
| STM32 电机驱动 | `/dev/rrc` | 底盘控制 |
| LiDAR 激光雷达 | `/dev/ttyUSB0` | 障碍检测/SLAM |
| USB 摄像头 | `/dev/video0` | 视觉感知 |
| 音频设备 | `/dev/snd` | 语音交互 |

#### 设备规则配置 (Linux)

在树莓派/Linux 环境下，需要安装 udev 规则以创建稳定的设备符号链接：

```bash
sudo cp config/udev/99-ac-fs32.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

安装后，硬件设备将自动映射为以下路径：

| 设备 | 符号链接 | 说明 |
|------|---------|------|
| STM32 控制板 | `/dev/rrc` | 电机/舵机/传感器控制 |
| MS200/LD19 LiDAR | `/dev/ldlidar` | 激光雷达 |
| WonderEcho Pro | `/dev/wonderecho` | 语音唤醒模块 |

> 注意：默认规则基于常见 USB 芯片 ID 配置。如设备未自动识别，请使用 `udevadm info -a /dev/ttyUSBx` 查看设备属性并调整规则。

#### 多平台构建
```bash
# ARM64 (树莓派)
docker buildx build --platform linux/arm64 -t ac_fs32:arm64 .

# AMD64 (开发机)
docker buildx build --platform linux/amd64 -t ac_fs32:amd64 .
```

#### 环境变量
| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PYTHONUNBUFFERED` | `1` | 禁用输出缓冲 |
| `AC_FS32_PLATFORM` | `car` | 平台类型：car / dog |

### 开发与生产配置

默认配置面向生产环境，监控服务（MonitorAPI）已关闭。

**开发环境启用监控**：修改 `config/system.json` 中 `monitor.enabled` 为 `true`，然后重启服务：

```json
{
  "monitor": {
    "enabled": true,
    "host": "127.0.0.1",
    "port": 9090
  }
}
```

启用后可通过 `http://localhost:9090` 访问监控面板，支持：
- REST API 查询系统状态、事件历史、子模块信息
- WebSocket 实时数据推送
- 事件发布与子模块控制

> ⚠️ 监控服务仅绑定 localhost，不建议在公网环境暴露。

## 项目结构

```
AC_FS32/
├── src/                         # 源代码根目录
│   ├── main.py                  # 主程序入口
│   ├── config.py                # 路径常量
│   ├── core/                    # 核心框架
│   │   ├── EventBus.py          # 事件总线（发布-订阅）
│   │   ├── StateStore.py        # 状态存储（轻量键值）
│   │   ├── DataBuffer.py        # 数据缓冲（重型数据）
│   │   ├── StreamChannel.py     # 流通道（实时数据）
│   │   ├── MainController.py    # 主控制器
│   │   ├── ConfigManager.py     # 配置管理
│   │   ├── ModelManager.py      # 模型管理
│   │   ├── MonitorAPI.py        # 监控服务（FastAPI + WebSocket）
│   │   ├── pub/                 # 公共事件/状态定义
│   │   ├── hal/                 # 硬件抽象层
│   │   │   ├── base.py          # 抽象基类（含 LidarDevice, ScanPoint）
│   │   │   ├── motor_driver.py  # STM32 电机驱动
│   │   │   ├── lidar_driver.py  # LiDAR 串口驱动（MS200/LD19）
│   │   │   ├── hal_win/         # Windows 平台实现
│   │   │   └── hal_linux/       # Linux/ARM 平台实现
│   │   └── init/                # 初始化系统
│   ├── sub/                     # 子模块（业务逻辑）
│   │   ├── logger/              # 日志
│   │   ├── controller/          # 底盘控制
│   │   │   └── kinematics/      # 运动学策略（Ackermann/Quadruped）
│   │   ├── voice_recognition/   # 语音识别
│   │   │   └── providers/       # ASR 提供者（Whisper/Aliyun）
│   │   ├── wakeup_word/         # 唤醒词检测
│   │   ├── text_to_speech/      # 语音合成
│   │   │   └── engines/         # TTS 引擎（Piper/Aliyun）
│   │   ├── perception_fusion/   # 感知融合（卡尔曼滤波 + 障碍物跟踪）
│   │   ├── object_tracking/     # 颜色追踪（LAB + PID）
│   │   ├── line_following.py    # 巡线（多 ROI + PID）—— 单文件子模块
│   │   ├── yolo_detector.py     # YOLOv5 目标检测 —— 单文件子模块
│   │   ├── hand_gesture/        # MediaPipe 手势识别
│   │   ├── lidar_controller/    # LiDAR 避障/跟随/巡逻
│   │   ├── slam/                # 2D 栅格 SLAM
│   │   ├── navigation/          # A* + DWA 导航
│   │   ├── llm_service/          # LLM 接口管理（多 Provider 支持）
│   │   ├── llm_agent/           # LLM Agent（对话管理 + 动作分发）
│   │   ├── calibration/         # 校准工具
│   │   ├── teleop.py            # 遥控（手柄/控制器）—— 单文件子模块
│   │   └── test/                # 测试脚本
│   ├── model/                   # AI 模型文件
│   └── web/                     # 监控前端（HTML/JS/CSS）
├── config/                      # 运行时配置（JSON）
│   ├── system.json              # 系统级配置
│   ├── submodules.json          # 子模块注册与启停
│   ├── chassis.json             # 底盘参数
│   ├── hal.json                 # HAL 设备配置
│   ├── voice_recognition.json   # 语音识别配置
│   ├── wakeup_word.json         # 唤醒词检测配置
│   ├── text_to_speech.json      # 语音合成配置
│   ├── object_tracking.json     # 颜色追踪配置
│   ├── line_following.json      # 巡线配置
│   ├── yolo_detector.json       # YOLO 检测配置
│   ├── hand_gesture.json        # 手势识别配置
│   ├── lidar_controller.json    # LiDAR 控制配置
│   ├── slam.json                # SLAM 配置
│   ├── navigation.json          # 导航配置
│   ├── llm_service.json          # LLM Provider 管理配置
│   ├── llm_agent.json           # LLM Agent 配置（动作注册表）
│   ├── calibration.json         # 校准配置
│   ├── teleop.json              # 遥控配置
│   ├── perception_fusion.json   # 感知融合配置
│   ├── cloud_api.json           # 云端 API 密钥（ASR/TTS，gitignored）
│   ├── prompts/                 # LLM 提示词模板
│   └── knowledge/               # RAG 知识文件
├── doc/                         # 文档
│   ├── GitWorkflow.md           # Git Flow 与提交规范
│   ├── SubmoduleDevelopment.md  # 子模块开发完整手册
│   └── firmware/                # STM32 固件文档
│       ├── README.md            # 固件文档索引
│       ├── PROTOCOL_REFERENCE.md # 串口协议完整参考
│       └── ARCHITECTURE_STM32.md # 固件系统架构
├── Dockerfile                   # Docker 镜像构建（多阶段）
├── docker-compose.yml           # Docker Compose 编排
├── CONTRIBUTING.md              # 贡献指南
├── CHANGELOG                    # 变更日志
├── LICENSE                      # MPL-2.0 许可证
└── README.md
```

## 文档

- **子模块开发手册**: [doc/SubmoduleDevelopment.md](doc/SubmoduleDevelopment.md)
- **Git 工作流规范**: [doc/GitWorkflow.md](doc/GitWorkflow.md)
- **STM32 固件文档**: [doc/firmware/README.md](doc/firmware/README.md)
  - [串口协议参考](doc/firmware/PROTOCOL_REFERENCE.md) · [固件架构](doc/firmware/ARCHITECTURE_STM32.md)
- **贡献指南**: [CONTRIBUTING.md](CONTRIBUTING.md)
- **AI 编程规范**: [.github/copilot-instructions.md](.github/copilot-instructions.md)
- **变更日志**: [CHANGELOG](CHANGELOG)

## 核心特性

- **事件驱动架构**: 基于 EventBus 的松耦合发布-订阅设计
- **状态管理**: StateStore 集中式轻量键值存储
- **数据缓冲**: DataBuffer 支持重型数据模块间传递
- **实时流**: StreamChannel 满则丢弃最旧帧
- **模块化设计**: 子模块独立开发、热重载、配置驱动
- **硬件抽象**: HAL 层自动检测平台（Linux/Windows），统一 API
- **监控面板**: FastAPI + WebSocket 实时监控，纯 HTML/JS 无需 npm

### Provider/Engine 可插拔架构

部分子模块支持多实现切换，通过配置文件选择：

| 模块 | 模式 | 离线 | 在线 |
|------|------|------|------|
| 语音识别 | Provider | Whisper | Aliyun Paraformer |
| 语音合成 | Engine | Piper | Aliyun Sambert |
| 唤醒词 | Method | Snowboy (软件VAD) | WonderEchoPro (硬件) |
| 运动学 | Strategy | Ackermann | Quadruped (占位) |

### 子模块一览

> **注**：部分轻量子模块为单 `.py` 文件（如 `line_following.py`、`yolo_detector.py`、`teleop.py`），无需目录结构。

| 子模块 | 说明 |
|--------|------|
| `logger` | 日志系统（最先初始化） |
| `controller` | 底盘控制 + 运动学策略 + 里程计 |
| `voice_recognition` | 语音识别（Whisper / Aliyun Provider） |
| `wakeup_word` | 唤醒词检测（Snowboy / WonderEchoPro） |
| `text_to_speech` | 语音合成（Piper / Aliyun Engine） |
| `interaction_manager` | 交互管理器 — 编排唤醒→TTS→ASR→LLM→动作完整语音交互流程，支持多轮对话 |
| `perception_fusion` | 感知融合（卡尔曼滤波 + 多传感器） |
| `object_tracking` | LAB 颜色追踪 + PID 控制 |
| `line_following` | 巡线 — 颜色线条检测与跟踪（单文件模块） |
| `yolo_detector` | YOLO 检测 — 基于 YOLOv5/v8 的目标检测（单文件模块） |
| `hand_gesture` | MediaPipe 手势识别 |
| `person_follower` | 人员跟随 — YOLO 人体检测 + LiDAR 避障 + 双 PID 跟随控制 |
| `lidar_controller` | LiDAR 避障 / 跟随 / 巡逻 |
| `slam` | 2D 栅格地图 + Bresenham 射线投射 |
| `navigation` | A* 全局规划 + DWA 局部规划 |
| `llm_service` | LLM 接口管理 — 多 Provider 支持（Aliyun/OpenAI/Ollama/自定义），插件式扩展 |
| `llm_agent` | LLM Agent — 对话管理 + 配置驱动动作分发（依赖 llm_service） |
| `calibration` | 线速度 / 角速度 / 舵机校准 |
| `teleop` | 遥控 — 手柄/键盘远程控制（单文件模块） |

### 多模态交互流程

系统支持完整的语音交互流水线：

```
唤醒词 ("小车") → TTS 提示 ("我在听") → ASR 语音识别
  → LLM 语义解析 → 动作分发 → TTS 反馈
```

支持的语音指令示例：
- "跟着我" → 启动人员跟随（YOLO 检测 + LiDAR 避障）
- "追踪红色" → 启动颜色追踪
- "亮红灯" → 控制 RGB 灯
- "停" → 停止当前动作

交互管理器支持多轮对话，唤醒后可连续下达多条指令。

## 许可证

[MPL-2.0](LICENSE)
