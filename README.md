# 🤖 AC_FS32

**端云协同模块化智能机器人控制系统**

![License](https://img.shields.io/badge/License-MPL--2.0-blue.svg)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Version](https://img.shields.io/badge/Version-0.9.2-green)
![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%20%7C%20Windows-orange)

AC_FS32 是一个**事件驱动、模块化**的智能机器人控制系统，运行在 Raspberry Pi (Linux/ARM) 及 Windows 开发环境上。系统通过 20 个可插拔子模块实现语音交互、LLM 语义解析、视觉感知、自主导航与实时监控，所有模块经由 EventBus 发布-订阅机制松耦合协作，支持 JSON 配置驱动的热重载与多平台硬件抽象。

---

## ✨ 核心特性

- 🧩 **模块化架构** — 20 个独立子模块，JSON 配置驱动启停与热重载
- 📡 **事件驱动** — EventBus 发布-订阅模式，松耦合，支持事件继承与多态分发
- 🤖 **多模态交互** — 唤醒词 → ASR → LLM 语义解析 → 动作分发 → TTS 反馈，支持多轮对话
- 🧠 **LLM 智能** — 多 Provider 支持 (Aliyun / OpenAI / Ollama / 自定义)，提示词模板，RAG 知识库
- 🔧 **硬件抽象** — HAL 层自动检测平台 (Linux / Windows)，统一设备 API
- 🗺️ **自主导航** — 2D SLAM 建图 + A* 全局规划 + DWA 局部避障
- 👁️ **视觉感知** — YOLOv8 检测、颜色追踪、手势识别、人员跟随 (PID + LiDAR 避障)
- 📊 **实时监控** — FastAPI + WebSocket Web 面板，REST API，性能指标，快捷指令

---

## 🏗️ 系统架构

> 📐 [使用 draw.io 打开交互式架构图](doc/diagrams/architecture.drawio)

```
                        ┌────────────────────────────────┐
                        │        MainController          │
                        │     (Lifecycle & Orchestration) │
                        └───────────┬────────────────────┘
                                    │
          ┌──────────┬──────────────┼──────────────┬──────────┐
          │          │              │              │          │
     ┌────▼────┐ ┌───▼────┐ ┌──────▼──────┐ ┌────▼────┐ ┌──▼───┐
     │EventBus │ │State   │ │ DataBuffer  │ │Stream   │ │ HAL  │
     │ Pub/Sub │ │ Store  │ │ Heavy Data  │ │Channel  │ │硬件层 │
     └────┬────┘ └───┬────┘ └──────┬──────┘ └────┬────┘ └──┬───┘
          │          │             │              │         │
     ┌────▼──────────▼─────────────▼──────────────▼─────────▼────┐
     │                      SubModules (20)                       │
     ├──────────┬───────────┬───────────┬───────────┬────────────┤
     │ 🎙️ 语音  │ 👁️ 视觉   │ 🗺️ 导航   │ 🧠 LLM    │ 🔧 控制   │
     │ ASR      │ YOLO      │ SLAM      │ Service   │ Chassis    │
     │ TTS      │ Tracking  │ A*+DWA    │ Agent     │ Motor      │
     │ Wakeup   │ Gesture   │ LiDAR     │ Prompts   │ Calibrate  │
     │ Interact │ Follower  │ Fusion    │ RAG       │ Teleop     │
     └──────────┴───────────┴───────────┴───────────┴────────────┘
```

---

## 🔄 多模态交互流程

> 📐 [使用 draw.io 打开交互式流程图](doc/diagrams/interaction_flow.drawio)

```
  ┌─────────┐    ┌──────────┐    ┌─────────┐    ┌──────────┐    ┌─────────┐
  │ Wakeup  │───▶│ TTS 提示  │───▶│  ASR    │───▶│   LLM    │───▶│ Action  │
  │ "小车"   │    │ "我在听"  │    │语音识别  │    │语义解析   │    │ 动作分发 │
  └─────────┘    └──────────┘    └─────────┘    └──────────┘    └────┬────┘
                                                                     │
                  ┌──────────┐    ┌──────────────────────────────────┘
                  │TTS 反馈   │◀───│ EventBus 发布对应事件
                  │"好的,跟着你"│    │ (底盘/LED/跟随/追踪...)
                  └──────────┘    └─────────────────────────
```

**语音指令示例：**

| 语音指令 | LLM 解析动作 | 系统响应 |
|---------|-------------|---------|
| "跟着我" | `follow_person` | YOLO 人体检测 + LiDAR 避障 + PID 跟随 |
| "追踪红色" | `track_color(red)` | LAB 颜色追踪 + PID 控制转向 |
| "亮红灯" | `set_rgb(255,0,0)` | STM32 RGB LED 控制 |
| "停" | `emergency_stop` | 立即停止所有运动 |

交互管理器支持多轮对话，唤醒后可连续下达多条指令。

---

## 💻 技术栈

| 层级 | 技术 |
|------|------|
| **核心框架** | Python 3.11 · asyncio · threading · dataclass |
| **Web 服务** | FastAPI · Uvicorn · WebSocket |
| **AI / ML** | PyTorch · OpenAI Whisper · YOLOv8 (Ultralytics) · MediaPipe · Piper-TTS |
| **LLM** | OpenAI API · Aliyun DashScope · Ollama · Custom Provider |
| **视觉** | OpenCV · Pillow |
| **硬件通信** | PySerial (STM32 UART) · PyAudio · ALSA · V4L2 |
| **部署** | Docker (multi-stage) · uv · systemd · udev |
| **监控** | FastAPI REST · WebSocket · psutil · Pico CSS |

---

## 🚀 快速开始

**环境要求**：Python 3.11+ · [uv](https://docs.astral.sh/uv/) 包管理器

```bash
# 克隆 & 安装
git clone https://github.com/ZhuchenZhong/AC_FS32.git && cd AC_FS32
uv sync

# 启动系统
uv run python src/main.py
```

> **平台切换**：编辑 `config/system.json` 中 `platform.type`（0=测试 / 1=小车 / 2=小狗）
>
> **监控面板**：设置 `config/system.json` 中 `monitor.enabled: true`，访问 `http://<IP>:9090`
>
> 📖 完整部署流程参见 [部署指南](doc/DEPLOYMENT.md)

---

## 🐳 Docker

```bash
docker compose build && docker compose up -d
```

| 设备 | 路径 | 用途 |
|------|------|------|
| STM32 电机驱动 | `/dev/rrc` | 底盘控制 |
| LiDAR 激光雷达 | `/dev/ttyUSB0` | 障碍检测 / SLAM |
| USB 摄像头 | `/dev/video0` | 视觉感知 |
| 音频设备 | `/dev/snd` | 语音交互 |

> 📖 设备映射、udev 规则、多平台构建等详见 [部署指南](doc/DEPLOYMENT.md)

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
| `yolo_detector` | YOLOv8 目标检测 | 单文件模块 |
| `hand_gesture` | MediaPipe 手势识别 | 目录模块 |
| `person_follower` | 人员跟随 — YOLO + LiDAR 避障 + 双 PID | 目录模块 |
| **导航与建图** | | |
| `lidar_controller` | LiDAR 避障 / 跟随 / 巡逻 | 目录模块 |
| `slam` | 2D 栅格 SLAM + Bresenham 射线投射 | 目录模块 |
| `navigation` | A* 全局规划 + DWA 局部规划 | 目录模块 |
| `perception_fusion` | 感知融合 — 卡尔曼滤波 + 多传感器 | 目录模块 |
| **LLM 智能** | | |
| `llm_service` | LLM 接口管理 — 多 Provider 插件式扩展 | 目录模块 |
| `llm_agent` | LLM Agent — 对话管理 + 配置驱动动作分发 | 目录模块 |
| **底盘控制** | | |
| `controller` | 底盘控制 + Ackermann 运动学 + 里程计 | 目录模块 |
| `calibration` | 线速度 / 角速度 / 舵机校准 | 目录模块 |
| `teleop` | 遥控 — 手柄 / 键盘远程控制 | 单文件模块 |
| **系统** | | |
| `logger` | 日志系统（最先初始化） | 目录模块 |

---

## 🔌 可插拔架构

部分模块支持离线 / 在线双方案，通过配置文件一键切换：

| 模块 | 离线方案 | 在线方案 | 切换方式 |
|------|---------|---------|---------|
| 语音识别 | Whisper | Aliyun Paraformer | config `provider` |
| 语音合成 | Piper | Aliyun Sambert | config `engine` |
| 唤醒词 | Snowboy (VAD) | WonderEcho Pro (硬件) | config `method` |
| LLM | Ollama (本地) | OpenAI / Aliyun | config `provider` |
| 运动学 | Ackermann | Quadruped (占位) | config `strategy` |

---

## 🗺️ Roadmap

**已完成 ✅**

- [x] 事件驱动核心架构 (EventBus, StateStore, DataBuffer, StreamChannel)
- [x] 硬件抽象层 HAL (串口 / 摄像头 / 音频 / LiDAR)
- [x] 20 个子模块完整实现
- [x] 多模态语音交互 (唤醒词 → ASR → LLM → 动作 → TTS)
- [x] LLM 多 Provider 架构 + RAG 知识库
- [x] 人员跟随 (YOLO + LiDAR + PID)
- [x] 2D SLAM + A* / DWA 导航
- [x] Docker 容器化部署
- [x] Web 实时监控面板
- [x] 配置驱动动作注册表

**规划中 🔜**

- [ ] ROS 2 桥接集成
- [ ] 3D 点云 SLAM
- [ ] 多机协同
- [ ] 云端 OTA 升级
- [ ] 语音情感识别
- [ ] 手势控制交互

---

## 📖 文档

| 文档 | 说明 |
|------|------|
| [系统架构](doc/ARCHITECTURE.md) | 核心组件、数据流、启动序列、LLM 架构 |
| [部署指南](doc/DEPLOYMENT.md) | Docker / 原生部署、硬件配置、故障排查 |
| [配置参考](doc/CONFIGURATION.md) | 全部 `config/*.json` 字段说明 |
| [子模块开发](doc/SubmoduleDevelopment.md) | 完整开发手册（架构 / 规范 / 示例 / 调试） |
| [Git 工作流](doc/GitWorkflow.md) | Git Flow 分支模型、Conventional Commits |
| [固件文档](doc/firmware/) | STM32 串口协议、固件架构 |
| [架构图 (.drawio)](doc/diagrams/) | 系统架构图、多模态交互流程图（draw.io 格式） |
| [贡献指南](CONTRIBUTING.md) | 参与贡献流程 |
| [变更日志](CHANGELOG) | 版本历史 |

---

## 📂 项目结构

```
AC_FS32/
├── src/
│   ├── main.py                  # 入口
│   ├── config.py                # 路径常量
│   ├── core/                    # 核心框架 (EventBus, HAL, Monitor...)
│   │   ├── pub/                 # 公共事件 / 状态定义
│   │   ├── hal/                 # 硬件抽象层 (Linux / Windows)
│   │   └── init/                # 初始化系统
│   ├── sub/                     # 子模块 (20 个业务模块)
│   ├── model/                   # AI 模型文件
│   └── web/                     # 监控前端 (HTML / JS / CSS)
├── config/                      # JSON 配置 + 提示词 + 知识库
├── doc/                         # 文档
├── Dockerfile                   # 多阶段构建
├── docker-compose.yml           # 容器编排
├── pyproject.toml               # 依赖管理 (uv)
└── LICENSE                      # MPL-2.0
```

---

## 📄 License

[MPL-2.0](LICENSE) © [k1d](https://github.com/ZhuchenZhong)
