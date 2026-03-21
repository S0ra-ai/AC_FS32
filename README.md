# AC_FS32

**端云协同模块化智能机器人控制系统**

![Version](https://img.shields.io/badge/Version-1.16.0-brightgreen?style=for-the-badge)

![License](https://img.shields.io/badge/License-MPL--2.0-blue.svg)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%20%7C%20Windows-orange)
![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)

AC_FS32 是一个**端云协同、事件驱动、模块化**的智能机器人控制系统。机器人端 (`src/`) 运行在 Raspberry Pi 上，通过 MQTT 遥测/控制和 WebSocket 流式数据与云端服务器通信；后端 (`backend/`) 基于 FastAPI 提供设备管理、地图建模、对话引擎等服务；前端 (`frontend/`) 基于 Vue 3 + Element Plus 构建统一控制台，实现仪表盘、设备管理、SLAM 地图可视化、智能对话等功能。

---

## ✨ 核心特性

- 🧩 **模块化架构** — 26+ 可插拔子模块，JSON 配置驱动启停与热重载
- 📡 **事件驱动** — EventBus 发布-订阅模式，松耦合，支持事件继承与多态分发
- 🤖 **双平台支持** — 小车 (Ackermann) / 四足机器人 (Quadruped)，配置切换
- 🧠 **混合 AI** — 三级语义理解：关键词匹配 (零延迟) → Ollama 本地 LLM → 在线 LLM
- 💬 **智能对话** — 在线 LLM 对话引擎，自然语言 → 意图解析 → 工作流编排 → 设备执行
- 🗺️ **SLAM 建图** — 本地/远程/混合三种模式，LiDAR 扫描 → 后端建模 → 前端可视化
- 📡 **MQTT 通信** — 设备遥测、状态上报、远程控制、配置推送 (QoS 0/1)
- 🌐 **WebSocket 流** — LiDAR 点云实时传输 (msgpack)、地图增量广播 (zlib)
- 🔐 **JWT 认证** — 用户注册/登录/角色权限 (admin / operator / viewer)
- 📊 **实时监控** — 嵌入式 MonitorAPI：REST + WebSocket 实时事件推送 + 7 页 Web 控制面板
- 🎛️ **统一控制台** — Vue 3 前端：仪表盘、设备管理、地图、对话、设置
- 🐳 **Docker 部署** — docker compose 一键启动后端 + MQTT Broker + Nginx
- 🏋️ **健身互动** — 仰卧起坐计数（MoveNet 姿态检测 + 角度状态机），可扩展运动引擎
- 🛠️ **CLI 工具链** — `--init` 首次初始化 / `--test` 硬件测试模式，开箱即用
- 🔧 **模型工具链** — `install_models.py` 统一下载/验证 AI 模型, COS 默认加速源 + 原始源回退
- ☁️ **COS 模型托管** — 腾讯云 COS 托管模型, APPID 自动检测, `--upload` 一键上传
- 🎯 **舵机校准** — 一键复位所有舵机到初始位置，atexit 安全保护

---

## 🏗️ 系统架构

<p align="center">
  <img src="doc/diagrams/architecture.svg" alt="AC_FS32 系统架构" width="100%"/>
</p>

> 📐 [使用 draw.io 编辑架构图](doc/diagrams/architecture.drawio)

---

## 📡 通信协议

### MQTT — 控制与遥测

| Topic | 方向 | QoS | 说明 |
|-------|------|-----|------|
| `ac_fs32/{device_id}/telemetry` | 机器人 → 服务器 | 0 | 电池/IMU/CPU 遥测 (5s 间隔) |
| `ac_fs32/{device_id}/status` | 机器人 → 服务器 | 1 | 在线状态/模块信息 (retain) |
| `ac_fs32/{device_id}/events` | 机器人 → 服务器 | 1 | 系统事件 (唤醒/错误/重启) |
| `ac_fs32/{device_id}/control` | 服务器 → 机器人 | 1 | 远程控制指令 |
| `ac_fs32/{device_id}/config` | 服务器 → 机器人 | 1 | 配置更新推送 |

### WebSocket — 流式数据

| 端点 | 方向 | 说明 |
|------|------|------|
| `/ws/stream/{device_id}` | 机器人 → 后端 | LiDAR 扫描 (msgpack 二进制) |
| `/ws/monitor/{device_id}` | 后端 → 前端 | 实时地图广播 (zlib 压缩) |
| `/ws/conversation/{device_id}` | 双向 | 实时对话 (JSON) |

---

## 💻 技术栈

| 层级 | 技术 |
|------|------|
| **机器人端** | Python 3.11 · asyncio · EventBus · 25 SubModules |
| **后端服务** | FastAPI · Uvicorn · SQLAlchemy · SQLite · Pydantic |
| **前端** | Vue 3 · Vite · Element Plus · Pinia · Axios |
| **通信** | paho-mqtt · WebSocket · msgpack · zlib |
| **认证** | JWT (HS256) · bcrypt · RBAC |
| **AI / ML** | PyTorch · Whisper · YOLOv5 · MediaPipe · Piper-TTS |
| **LLM** | Ollama (本地) · OpenAI / Aliyun (在线) · 关键词匹配 |
| **导航** | 2D SLAM · A* · DWA · 卡尔曼滤波 |
| **硬件** | PySerial (STM32 UART) · PyAudio · ALSA · V4L2 · LiDAR |
| **部署** | Docker Compose · Nginx · Mosquitto · uv · systemd |

---

## 🚀 快速开始

### 方式一：Docker Compose（推荐）

```bash
# 克隆项目
git clone https://github.com/ZhuchenZhong/AC_FS32.git && cd AC_FS32

# 配置环境变量
cp .env.example .env
# 编辑 .env，填写必要配置

# 一键启动（后端 + MQTT Broker + Nginx）
docker compose up -d

# 访问前端控制台
# http://localhost:80 (通过 Nginx) 或 http://localhost:8000 (直连后端)
```

### 方式二：手动部署

**后端 + 前端**

```bash
# 安装后端依赖（使用 uv）
pip install uv
cd backend && uv sync

# 启动后端
uvicorn backend.main:app --host 0.0.0.0 --port 8000

# 构建前端
cd frontend && npm install && npm run build
```

**机器人端（树莓派）**

```bash
# 安装依赖
uv sync
# 安装 Linux 平台包
sudo apt install -y python3-picamera2 python3-pyalsaaudio

# 配置
cp .env.example .env && vim .env

# 启动机器人控制系统
uv run python src/main.py

# 首次初始化（检查依赖、下载模型，COS 加速）
uv run python src/main.py --init

# 上传模型到 COS（仅 Windows，项目所有者）
uv run python src/main.py --init --upload

# 上传模型到 COS（协作者，需提供凭证）
uv run python src/main.py --init --upload --secret-id <ID> --secret-key <KEY>

# 使用原始源下载模型（跳过 COS）
uv run python scripts/install_models.py --prefer-original

# 硬件功能测试
uv run python src/main.py --test tts          # 语音合成测试
uv run python src/main.py --test asr          # 语音识别测试
uv run python src/main.py --test controller   # 底盘控制测试
uv run python src/main.py --test all          # 全部测试
```

> **注意**：mediapipe 在 aarch64 (树莓派) 上自动跳过，不影响系统运行。

> **平台切换**：编辑 `config/system.json` 中 `platform.type`（0=测试 / 1=小车 / 2=小狗）
>
> 📖 完整部署流程参见 [部署指南](doc/DEPLOYMENT.md)

---

## 🚀 树莓派部署

```bash
# 一键部署（udev + 依赖 + .env + systemd）
sudo bash scripts/install.sh

# systemd 服务管理
sudo systemctl enable ac_fs32     # 开机自启
sudo systemctl start ac_fs32      # 启动服务
sudo systemctl status ac_fs32     # 查看状态
journalctl -u ac_fs32 -f          # 查看日志
```

---

## 🐳 Docker

```bash
docker compose up -d
```

**服务组件**：

| 服务 | 端口 | 说明 |
|------|------|------|
| `backend` | 8000 | FastAPI 后端 + 前端静态文件 |
| `mosquitto` | 1883 | MQTT Broker |
| `nginx` | 80 | 反向代理（可选，`--profile with-nginx`） |

**树莓派设备映射**（机器人端独立部署）：

| 设备 | 路径 | 用途 |
|------|------|------|
| STM32 电机驱动 | `/dev/rrc` | 底盘控制 |
| LiDAR 激光雷达 | `/dev/ttyUSB0` | 障碍检测 / SLAM |
| USB 摄像头 | `/dev/video0` | 视觉感知 |
| 音频设备 | `/dev/snd` | 语音交互 |

---

## 🧩 子模块一览

> 单文件模块以 `.py` 标注，其余均为目录模块。

| 子模块 | 说明 | 类型 |
|--------|------|------|
| **语音交互** | | |
| `voice_recognition` | 语音识别 (Whisper / Aliyun Paraformer) | 目录模块 |
| `wakeup_word` | 唤醒词检测 (Snowboy / WonderEcho Pro) | 目录模块 |
| `text_to_speech` | 语音合成 (Piper / Aliyun Sambert) | 目录模块 |
| `interaction_manager` | 交互编排：唤醒→TTS→ASR→LLM→动作，多轮对话 | 目录模块 |
| **视觉感知** | | |
| `object_tracking` | LAB 颜色追踪 + PID 控制 | 目录模块 |
| `line_following` | 巡线 — 多 ROI 颜色检测与跟踪 | 单文件模块 |
| `yolo_detector` | YOLOv5 目标检测 | 单文件模块 |
| `hand_gesture` | MediaPipe 手势识别 | 目录模块 |
| `person_follower` | 人员跟随 — YOLO + LiDAR 避障 + 双 PID | 目录模块 |
| `nano_tracker` | NanoTrack 目标追踪 — ONNX 轻量级追踪 + PID 跟随 | 目录模块 |
| `fall_detection` | 跌倒检测 — MoveNet 姿态估计 + 3帧时序判定 | 目录模块 |
| `qr_detector` | QR 码检测 — OpenCV 解码 + 去重冷却 | 目录模块 |
| **导航与建图** | | |
| `lidar_controller` | LiDAR 避障 / 跟随 / 巡逻 | 目录模块 |
| `slam` | 2D 栅格 SLAM (本地/远程/混合模式) | 目录模块 |
| `navigation` | A* 全局规划 + DWA 局部规划 | 目录模块 |
| `perception_fusion` | 感知融合 — 卡尔曼滤波 + 多传感器 | 目录模块 |
| **通信** | | |
| `mqtt_client` | MQTT 客户端 — 遥测上报、远程控制、事件推送 | 目录模块 |
| `ws_streamer` | WebSocket 流 — LiDAR/视频数据传输到后端 | 目录模块 |
| **LLM 智能** | | |
| `llm_service` | LLM 接口管理 — 多 Provider (Ollama/Aliyun/OpenAI) | 目录模块 |
| `llm_agent` | LLM Agent — 混合语义 + 配置驱动动作分发 | 目录模块 |
| **底盘控制** | | |
| `controller` | 底盘控制 + Ackermann 运动学 + 里程计 | 目录模块 |
| `calibration` | 线速度 / 角速度 / 舵机校准 | 目录模块 |
| `teleop` | 遥控 — 手柄 / 键盘远程控制 | 单文件模块 |
| **系统** | | |
| `logger` | 日志系统（最先初始化） | 目录模块 |
| **健身互动** | | |
| `situp_counter` | 仰卧起坐计数 — MoveNet 姿态检测 + cos角度状态机 | 目录模块 |

---

## 🔌 可插拔子模块架构

<p align="center">
  <img src="doc/diagrams/submodule_arch.svg" alt="子模块插件架构" width="100%"/>
</p>

> 📐 [使用 draw.io 编辑架构图](doc/diagrams/submodule_arch.drawio)

部分模块支持离线 / 在线双方案，通过配置文件一键切换：

| 模块 | 离线方案 | 在线方案 | 切换方式 |
|------|---------|---------|---------|
| 语音识别 | Whisper | Aliyun Paraformer | config `provider` |
| 语音合成 | Piper | Aliyun Sambert | config `engine` |
| 唤醒词 | Snowboy (VAD) | WonderEcho Pro (硬件) | config `method` |
| LLM (机器人端) | Ollama (0.5B/1.5B) | OpenAI / Aliyun | config `provider` |
| LLM (后端对话) | — | OpenAI / Aliyun (在线) | config `provider` |
| SLAM | 本地栅格 | 远程后端处理 | config `mode` |

---

## 📖 文档

| 文档 | 说明 |
|------|------|
| [系统架构](doc/ARCHITECTURE.md) | 核心组件、数据流、启动序列、通信架构 |
| [部署指南](doc/DEPLOYMENT.md) | Docker / 原生部署、硬件配置、故障排查 |
| [配置参考](doc/CONFIGURATION.md) | 全部 `config/*.json` 字段说明 |
| [子模块开发](doc/SubmoduleDevelopment.md) | 完整开发手册（架构 / 通信 / 规范 / 示例） |
| [后端 API](doc/idea/backend_api.md) | 后端全部 REST / WebSocket API 端点文档 |
| [Git 工作流](doc/GitWorkflow.md) | Git Flow 分支模型、Conventional Commits |
| [固件文档](doc/firmware/) | STM32 串口协议、固件架构 |
| [用户场景图](doc/diagrams/user_scenario.svg) | 视障辅助机器人应用场景示意 (端云协同) |
| [架构图 (.drawio)](doc/diagrams/) | 系统架构图、多模态交互流程图 |
| [文档导航](doc/INDEX.md) | 按角色分类的文档索引 (用户 / 开发者 / 架构师) |
| [贡献指南](CONTRIBUTING.md) | 参与贡献流程 |
| [变更日志](CHANGELOG) | 版本历史 |

---

## 📂 项目结构

```
AC_FS32/
├── src/                             # 🤖 机器人端（树莓派）
│   ├── main.py                      # 入口
│   ├── config.py                    # 路径常量
│   ├── core/                        # 核心框架 (EventBus, HAL, Monitor...)
│   │   ├── pub/                     # 公共事件 / 状态定义
│   │   ├── hal/                     # 硬件抽象层 (Linux / Windows)
│   │   └── init/                    # 初始化系统 + SubModule 基类
│   ├── sub/                         # 子模块 (25 个业务模块)
│   │   ├── mqtt_client/             # MQTT 通信客户端
│   │   ├── ws_streamer/             # WebSocket 流数据客户端
│   │   ├── slam/                    # SLAM 建图 (本地/远程/混合)
│   │   ├── llm_agent/               # 混合语义理解 (关键词+Ollama+在线)
│   │   └── ...                      # 语音、视觉、导航、控制等模块
│   ├── model/                       # AI 模型文件
│   └── web/                         # 机器人端监控前端
├── backend/                         # 🖥️ 后端服务（FastAPI）
│   ├── main.py                      # FastAPI 入口 + WebSocket 端点
│   ├── config.py                    # 后端配置 (DB/MQTT/JWT/CORS)
│   ├── auth/                        # JWT 认证 (注册/登录/RBAC)
│   ├── devices/                     # 设备管理 (注册/状态/心跳)
│   ├── control/                     # 远程控制 (REST → MQTT → 机器人)
│   ├── mapping/                     # 地图建模 (SLAM 处理/存储/查询)
│   ├── analytics/                   # 数据分析 (遥测查询/统计)
│   ├── conversation/                # 对话引擎 (LLM 理解→工作流→执行)
│   ├── mqtt_bridge/                 # MQTT 桥接 (Broker 连接/消息路由)
│   ├── streaming/                   # 流服务 (LiDAR 接收/地图广播)
│   ├── database/                    # 数据库 (SQLAlchemy ORM/初始化)
│   └── schemas/                     # Pydantic 共享模型
├── frontend/                        # 🌐 前端控制台（Vue 3）
│   ├── src/
│   │   ├── views/                   # 页面 (Dashboard/Devices/Map/Chat/Settings)
│   │   ├── components/              # 组件 (ControlPad/NavSidebar...)
│   │   ├── stores/                  # Pinia 状态 (auth/device)
│   │   ├── api/                     # Axios API 客户端
│   │   └── router/                  # Vue Router
│   └── package.json                 # 前端依赖
├── config/                          # JSON 配置 + 提示词 + 知识库
├── data/                            # 运行时数据 (SQLite DB 等)
├── doc/                             # 文档
├── docker-compose.yml               # Docker 编排 (后端+Mosquitto+Nginx)
├── Dockerfile                       # 后端多阶段构建
├── pyproject.toml                   # 机器人端依赖管理 (uv)
└── LICENSE                          # MPL-2.0
```

---

## 🗺️ Roadmap

| 版本 | 状态 | 主要内容 |
|------|------|----------|
| v1.0.0 | ✅ 完成 | 核心框架迁移 (ROS2 → EventBus) |
| v1.1.0 | ✅ 完成 | 通信层 (MQTT/WS)、后端 API、前端控制台 |
| v1.2.0 | ✅ 完成 | 预制指令集、语音对话、校准系统、代码质量 |
| v1.3.0 | ✅ 完成 | 安全加固、跌倒检测 / 目标追踪 / QR码 迁移 |
| v1.4.0 | ✅ 完成 | 健身互动系统（仰卧起坐计数、运动引擎） |
| v1.5.0 | ✅ 完成 | LLM 服务统一化、离线管线默认、`--init` 初始化模式 |
| v1.6.0 | ✅ 完成 | `--test` 硬件功能测试模式 |
| v1.7.0 | ✅ 完成 | Monitor 系统扩展 + 7 页 Web 控制面板重设计 |
| v1.7.2 | ✅ 完成 | TTS 音频通道修复、唤醒词 TTS 反馈 |
| v1.8.0 | ✅ 完成 | WorkflowEngine 工作流引擎 + Monitor v5.0 |
| v1.9.0 | ✅ 完成 | Monitor v6.0 全面重构 (现代化UI + 完整系统可见性) |
| v1.10.0 | ✅ 完成 | 语音Bug修复 + Monitor v7.0 UX全面优化 |
| v1.11.0 | ✅ 完成 | 开发文档补全 (Backend README, MonitorAPI 文档) |
| v1.12.0 | ✅ 完成 | 舵机复位功能 (HAL servo_reset_to_home) |
| v1.13.0 | ✅ 完成 | 模型统一下载工具 (install_models.py) |
| v1.14.0 | ✅ 完成 | 腾讯云 COS 模型托管 + --upload CLI |
| v1.15.1 | ✅ 完成 | COS 默认下载源 + APPID 自动检测 + 认证增强 + 用户场景图 |
| v1.15.3 | ✅ 完成 | 文档大范围重构: 归档整理、缺失 SVG 导出、TOC 导航、内容去重 |
| v1.15.4 | ✅ 完成 | 全量图表字体修复 + 文档导航页 + 监视器集成文档 + CHANGELOG 时间修正 |
| v2.0 | 📋 计划 | 四足深度适配、实时视频流、前端移动端适配 |

---

## 📄 License

[MPL-2.0](LICENSE) © [k1d](https://github.com/ZhuchenZhong)
