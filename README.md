# AC_FS32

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
- 🤖 **多模态交互** — 唤醒词 → ASR → LLM 语义解析（意图分类 / 前置条件检查 / 反馈闭环）→ 动作分发 → TTS 反馈
- 🧠 **LLM 智能** — 多 Provider 支持 (Aliyun / OpenAI / 自定义)，提示词模板，RAG 知识库
- 🔧 **硬件抽象** — HAL 层自动检测平台 (Linux / Windows)，统一设备 API
- 🎯 **语义处理** — 4 种意图分类（question / command / calibration / config），前置条件自动检查，ActionResult 反馈闭环
- 🗺️ **自主导航** — 2D SLAM 建图 + A* 全局规划 + DWA 局部避障
- 👁️ **视觉感知** — YOLOv5 检测、颜色追踪、手势识别、人员跟随 (PID + LiDAR 避障)
- 📊 **实时监控** — FastAPI + WebSocket Web 面板，REST API，性能指标，快捷指令

---

## 🏗️ 系统架构

<p align="center">
  <img src="doc/diagrams/architecture.svg" alt="AC_FS32 系统架构" width="100%"/>
</p>

> 📐 [使用 draw.io 编辑架构图](doc/diagrams/architecture.drawio)

---

## 📡 事件驱动通信

<p align="center">
  <img src="doc/diagrams/event_driven.svg" alt="事件驱动通信机制" width="100%"/>
</p>

> 📐 [使用 draw.io 编辑通信图](doc/diagrams/event_driven.drawio)

---

## 🔄 多模态交互流程

<p align="center">
  <img src="doc/diagrams/interaction_flow.svg" alt="多模态交互流程" width="100%"/>
</p>

> 📐 [使用 draw.io 编辑流程图](doc/diagrams/interaction_flow.drawio)

---

## 💻 技术栈

| 层级 | 技术 |
|------|------|
| **核心框架** | Python 3.11 · asyncio · threading · dataclass |
| **Web 服务** | FastAPI · Uvicorn · WebSocket |
| **AI / ML** | PyTorch · OpenAI Whisper · YOLOv5 (Ultralytics) · MediaPipe · Piper-TTS |
| **LLM** | OpenAI API · Aliyun DashScope · Custom Provider |
| **视觉** | OpenCV · Pillow |
| **硬件通信** | PySerial (STM32 UART) · PyAudio · ALSA · V4L2 |
| **部署** | Docker (multi-stage) · uv · systemd · udev |
| **监控** | FastAPI REST · WebSocket · psutil · Pico CSS |

---

## 🚀 快速开始

**环境要求**：Python 3.11+ · [uv](https://docs.astral.sh/uv/) 包管理器

```bash
# 1. 克隆 & 安装
git clone https://github.com/ZhuchenZhong/AC_FS32.git && cd AC_FS32
uv sync

# 2. 配置（复制模板并填写 API Key 等）
cp .env.example .env
# 编辑 .env，至少填写 AC_FS32_ALIYUN_API_KEY

# 3. 启动系统（首次启动自动导入 .env → config/*.json）
uv run python src/main.py
```

> **首次启动**：系统读取 `.env` 文件并将配置写入 `config/*.json`，完成后标记 `env_imported`，后续启动仅使用 JSON 配置。
>
> **平台切换**：编辑 `config/system.json` 中 `platform.type`（0=测试 / 1=小车 / 2=小狗）
>
> **监控面板**：设置 `config/system.json` 中 `monitor.enabled: true`，访问 `http://<IP>:9090`
>
> 📖 完整部署流程参见 [部署指南](doc/DEPLOYMENT.md)

---

## ⚙️ 配置说明

### 环境变量（`.env`）

首次部署时复制 `.env.example` → `.env`，填写后启动系统自动导入。**后续修改请直接编辑 `config/*.json`。**

所有 LLM 提供商均使用 **OpenAI 兼容协议**（`base_url` + `api_key`），可接入阿里云 DashScope、DeepSeek、Moonshot、智谱等任意兼容服务。

| 环境变量 | 说明 | 默认值 | 写入目标 |
|----------|------|--------|----------|
| `AC_FS32_PLATFORM` | 平台类型 (`test` / `car` / `dog`) | `car` | `system.json` |
| **LLM 服务** | | | |
| `AC_FS32_LLM_PROVIDER` | 默认 LLM 提供商 (`aliyun` / `openai`) | `aliyun` | `llm_service.json` |
| `AC_FS32_ALIYUN_API_KEY` | 阿里云 DashScope API Key | — | `llm_service.json` |
| `AC_FS32_ALIYUN_BASE_URL` | 阿里云 Base URL | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `llm_service.json` |
| `AC_FS32_ALIYUN_MODEL` | 阿里云默认模型 | `qwen-max-latest` | `llm_service.json` |
| `AC_FS32_OPENAI_API_KEY` | OpenAI 兼容 API Key（可选） | — | `llm_service.json` |
| `AC_FS32_OPENAI_BASE_URL` | OpenAI 兼容 Base URL | `https://api.openai.com/v1` | `llm_service.json` |
| `AC_FS32_OPENAI_MODEL` | OpenAI 兼容默认模型 | `gpt-4o` | `llm_service.json` |
| **语音识别 (ASR)** | | | |
| `AC_FS32_ASR_PROVIDER` | ASR 引擎 (`whisper` / `aliyun`) | `whisper` | `voice_recognition.json` |
| `AC_FS32_ASR_MODEL_SIZE` | Whisper 模型大小 (`tiny`/`base`/`small`/`medium`/`large`) | `base` | `voice_recognition.json` |
| `AC_FS32_ASR_DEVICE` | 推理设备 (`cpu` / `cuda`) | `cpu` | `voice_recognition.json` |
| **语音合成 (TTS)** | | | |
| `AC_FS32_TTS_ENGINE` | TTS 引擎 (`piper` / `aliyun`) | `piper` | `text_to_speech.json` |
| **唤醒词** | | | |
| `AC_FS32_WAKEUP_WORDS` | 唤醒词列表（逗号分隔，运行时可语音修改） | `小车,小狗` | `wakeup_word.json` |
| **系统** | | | |
| `AC_FS32_MONITOR_ENABLED` | 监控面板开关 | `false` | `system.json` |
| `AC_FS32_MONITOR_HOST` | 监控绑定地址 | `0.0.0.0` | `system.json` |
| `AC_FS32_MONITOR_PORT` | 监控端口 | `9090` | `system.json` |
| `AC_FS32_LOG_LEVEL` | 日志级别 (`DEBUG`/`INFO`/`WARNING`/`ERROR`) | `INFO` | `system.json` |

### 核心配置文件

| 配置文件 | 说明 |
|----------|------|
| `config/system.json` | 平台类型、监控面板、日志级别、硬件开关 |
| `config/llm_service.json` | LLM 提供商（API Key、模型、Base URL），OpenAI 兼容协议 |
| `config/llm_agent.json` | LLM Agent 配置、Function Call 动作注册表 |
| `config/submodules.json` | 子模块注册与启用控制 |
| `config/controller.json` | 底盘运动学参数（小车/阿克曼）、PID、安全限速 |
| `config/controller_quadruped.json` | 四足平台配置（步态、姿态、舵机映射、IMU 自平衡） |
| `config/servo_deviation.json` | 四足舵机校准偏差值 |
| `config/hal.json` | HAL 硬件设备配置（摄像头、音频、串口） |
| `config/voice_recognition.json` | 语音识别（Whisper 离线 / Aliyun 在线） |
| `config/text_to_speech.json` | 语音合成（Piper 离线 / Aliyun 在线） |
| `config/wakeup_word.json` | 唤醒词配置（词表、灵敏度、检测方式） |

> 📖 全部配置字段说明参见 [配置参考文档](doc/CONFIGURATION.md)

---

## 🚀 树莓派部署

```bash
# 一键部署（udev + 依赖 + .env + systemd）
sudo bash scripts/install.sh

# 仅安装 udev 规则（设备符号链接）
sudo bash scripts/setup_udev.sh

# systemd 服务管理
sudo systemctl enable ac_fs32     # 开机自启
sudo systemctl start ac_fs32      # 启动服务
sudo systemctl status ac_fs32     # 查看状态
journalctl -u ac_fs32 -f          # 查看日志
```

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
| `yolo_detector` | YOLOv5 目标检测 | 单文件模块 |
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
| LLM | — | OpenAI / Aliyun / 自定义 | config `provider` |
| 运动学 | Ackermann | Quadruped (占位) | config `strategy` |

---

## 🔧 校准指南

系统支持语音触发硬件校准，TTS 全程引导：

| 设备 | 语音指令 | 操作要求 |
|------|----------|----------|
| IMU | "校准IMU" | 将机器人放在水平面上，保持静止 30 秒 |
| 摄像头 | "校准摄像头" | 将棋盘格标定板放置在摄像头前 |
| LiDAR | "校准雷达" | 无需操作，系统自动配置滤波参数 |

校准结果自动保存到 `config/calibration.json`，查询校准状态可语音说"校准状态"。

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

- [ ] 3D 点云 SLAM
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
