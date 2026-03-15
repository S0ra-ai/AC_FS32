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
pip install -r src/requirements.txt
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
│   │   └── init/                # 初始化系统
│   ├── sub/                     # 子模块（业务逻辑）
│   │   ├── logger/              # 日志
│   │   ├── controller/          # 底盘控制
│   │   ├── voice_recognition/   # 语音识别
│   │   ├── wakeup_word/         # 唤醒词检测
│   │   ├── text_to_speech/      # 语音合成
│   │   ├── perception_fusion/   # 感知融合
│   │   └── test/                # 测试脚本
│   ├── model/                   # AI 模型文件
│   └── web/                     # 监控前端（HTML/JS/CSS）
├── config/                      # 运行时配置（JSON）
├── doc/                         # 文档
├── CONTRIBUTING.md              # 贡献指南
├── CHANGELOG                    # 变更日志
├── LICENSE                      # MPL-2.0 许可证
└── README.md
```

## 文档

- **子模块开发手册**: [doc/SubmoduleDevelopment.md](doc/SubmoduleDevelopment.md)
- **Git 工作流规范**: [doc/GitWorkflow.md](doc/GitWorkflow.md)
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

## 许可证

[MPL-2.0](LICENSE)
