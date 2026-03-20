# AC_FS32 部署指南

> 本文档描述如何在树莓派或开发机上部署和运行 AC_FS32 系统。

---

## 1. 环境要求

### 1.1 硬件

| 项目 | 要求 |
|------|------|
| 主控板 | Raspberry Pi 4B+（推荐 4GB+ 内存） |
| 电机控制板 | STM32F4 串口控制器 |
| 摄像头 | USB 摄像头（V4L2 兼容） |
| 麦克风 | USB 麦克风或环形麦克风阵列 |
| 扬声器 | USB 或 3.5mm 音频输出 |
| LiDAR | MS200 / LD19 / A1 / G4（可选） |

### 1.2 软件

| 项目 | 要求 |
|------|------|
| 操作系统 | Ubuntu 22.04（树莓派）/ Windows 10+（开发） |
| Python | 3.11 |
| 包管理器 | [uv](https://github.com/astral-sh/uv)（推荐）或 pip |
| Docker | Docker Engine 24+（可选，推荐生产环境） |

---

## 2. Docker 部署（推荐）

Docker 部署是生产环境的推荐方式，提供一致的运行环境和简单的管理。

### 2.1 构建镜像

```bash
docker compose build
```

镜像采用多阶段构建：
- **构建阶段**：安装编译工具（cmake、pkg-config）+ `uv sync` 安装依赖
- **运行阶段**：仅包含运行时依赖，镜像体积更小

### 2.2 运行

```bash
# 后台启动
docker compose up -d

# 前台启动（查看日志）
docker compose up

# 停止
docker compose down
```

### 2.3 设备映射

`docker-compose.yml` 中已配置以下设备映射：

| 主机设备 | 容器设备 | 用途 |
|----------|----------|------|
| `/dev/rrc` | `/dev/rrc` | STM32 电机控制器 |
| `/dev/ttyUSB0` | `/dev/ttyUSB0` | LiDAR |
| `/dev/video0` | `/dev/video0` | 摄像头 |
| `/dev/snd` | `/dev/snd` | 音频设备 |

> **注意**：容器以 `privileged: true` 运行以访问硬件设备。

### 2.4 Volume 挂载

| 主机路径 | 容器路径 | 模式 | 用途 |
|----------|----------|------|------|
| `./config` | `/app/config` | 只读 | 运行时配置 |
| `./logs` | `/app/logs` | 读写 | 日志文件 |
| `./src/model` | `/app/src/model` | 只读 | AI 模型文件 |
| `ac_fs32_data` | `/app/data` | 读写 | 持久化数据 |

### 2.5 平台选择

通过环境变量 `AC_FS32_PLATFORM` 设置平台类型（优先于配置文件）：

```bash
# 小车平台
AC_FS32_PLATFORM=car docker compose up -d

# 四足机器人
AC_FS32_PLATFORM=dog docker compose up -d

# 测试模式（无硬件）
AC_FS32_PLATFORM=test docker compose up -d
```

### 2.6 日志查看

```bash
# 实时跟踪日志
docker compose logs -f

# 查看最近 100 行
docker compose logs --tail 100

# 仅查看 ac_fs32 服务日志
docker compose logs -f ac_fs32
```

---

## 3. 原生部署

### 3.1 安装 uv 包管理器

```bash
# Linux / macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 3.2 安装依赖

```bash
cd AC_FS32

# 安装所有依赖（使用 uv.lock 锁文件）
uv sync
```

### 3.3 运行

```bash
# 使用 uv 运行（自动使用虚拟环境）
uv run python src/main.py

# 首次初始化（检查依赖、下载模型）
uv run python src/main.py --init

# 硬件功能测试
uv run python src/main.py --test tts          # 语音合成测试
uv run python src/main.py --test asr          # 语音识别测试
uv run python src/main.py --test controller   # 底盘控制测试
uv run python src/main.py --test all          # 全部测试
```

或手动激活虚拟环境：

```bash
source .venv/bin/activate   # Linux
.venv\Scripts\activate      # Windows

python src/main.py
```

---

## 4. 硬件配置

### 4.1 udev 规则安装

udev 规则为硬件设备创建固定的符号链接，避免设备路径变化。

```bash
# 复制规则文件
sudo cp config/udev/99-ac-fs32.rules /etc/udev/rules.d/

# 重新加载规则
sudo udevadm control --reload-rules
sudo udevadm trigger
```

安装后的设备映射：

| 符号链接 | 硬件 | 说明 |
|----------|------|------|
| `/dev/rrc` | STM32F4 | 电机控制器（树莓派 UART） |
| `/dev/ldlidar` | MS200/LD19 | LiDAR（CH340 USB 转串口） |
| `/dev/wonderecho` | WonderEcho Pro | 语音模块（CH341 USB 转串口） |

### 4.2 串口权限

将用户加入 `dialout` 组以获取串口访问权限：

```bash
sudo usermod -aG dialout $USER

# 注销并重新登录以生效
```

### 4.3 摄像头

检测 V4L2 设备：

```bash
# 列出视频设备
v4l2-ctl --list-devices

# 查看设备能力
v4l2-ctl -d /dev/video0 --all

# 测试摄像头
ffplay /dev/video0
```

默认配置：640×480 @ 30fps, YUYV 格式（见 `config/hal.json`）。

### 4.4 音频

ALSA 音频设备配置：

```bash
# 列出录音设备
arecord -l

# 列出播放设备
aplay -l

# 测试录音
arecord -d 3 -f S16_LE -r 16000 test.wav

# 测试播放
aplay test.wav
```

默认配置：44100Hz, 单声道, int16 格式（见 `config/hal.json`）。

---

## 5. 生产环境配置

### 5.1 配置文件调整

#### config/system.json

```json
{
  "platform": {
    "type": 1               // 1=小车, 2=小狗
  },
  "monitor": {
    "enabled": false,        // 生产环境关闭监控（减少资源消耗）
    "host": "0.0.0.0",       // 如需远程监控，改为 0.0.0.0
    "port": 9090
  },
  "logging": {
    "default_level": "INFO"  // 生产环境使用 INFO 级别
  }
}
```

#### config/submodules.json

根据实际需求启用/禁用模块。生产环境建议启用：

```json
{
  "enabled_modules": [
    "logger",
    "controller",
    "wakeup_word",
    "voice_recognition",
    "text_to_speech",
    "interaction_manager",
    "llm_service",
    "llm_agent"
  ]
}
```

### 5.2 日志配置

- 生产环境日志级别设为 `INFO`
- 日志文件保存在 `logs/` 目录
- 建议配置 logrotate 定期清理日志

### 5.3 自动重启

#### 方式一：Docker（推荐）

`docker-compose.yml` 已配置 `restart: unless-stopped`，容器异常退出后自动重启。

#### 方式二：systemd service

创建 `/etc/systemd/system/ac_fs32.service`：

```ini
[Unit]
Description=AC_FS32 Robot Controller
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/AC_FS32
ExecStart=/home/pi/.local/bin/uv run python src/main.py
Restart=always
RestartSec=5
Environment=AC_FS32_PLATFORM=car

[Install]
WantedBy=multi-user.target
```

启用并启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable ac_fs32
sudo systemctl start ac_fs32

# 查看状态
sudo systemctl status ac_fs32

# 查看日志
journalctl -u ac_fs32 -f
```

---

## 6. 故障排查

### 6.1 串口无权限

**症状**：`Permission denied: '/dev/rrc'` 或 `/dev/ttyAMA0`

**解决**：
```bash
# 方法一：加入 dialout 组（推荐）
sudo usermod -aG dialout $USER
# 注销重新登录

# 方法二：临时修改权限
sudo chmod 666 /dev/rrc

# 方法三：检查 udev 规则是否生效
ls -la /dev/rrc
# 如不存在，重新安装 udev 规则
```

### 6.2 摄像头未检测到

**症状**：`No video device found` 或 `/dev/video0 not found`

**解决**：
```bash
# 检查设备是否存在
ls /dev/video*

# 检查内核模块
lsmod | grep uvcvideo

# 加载驱动
sudo modprobe uvcvideo

# 检查 USB 设备
lsusb
```

### 6.3 模块加载失败

**症状**：`Failed to load submodule: xxx`

**解决**：
```bash
# 检查依赖是否安装
uv sync

# 查看详细错误日志
cat logs/ac_fs32.log | grep ERROR

# 禁用问题模块（编辑 config/submodules.json）
# 将模块的 "enabled" 设为 false
```

### 6.4 LiDAR 连接异常

**症状**：`LiDAR device not found` 或 `Serial timeout`

**解决**：
```bash
# 检查设备
ls -la /dev/ldlidar /dev/ttyUSB*

# 检查串口参数（波特率 230400）
stty -F /dev/ldlidar

# 检查 USB 转串口芯片
lsusb | grep -i ch340

# 重新安装 udev 规则
sudo cp config/udev/99-ac-fs32.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

### 6.5 音频设备问题

**症状**：`No audio input/output device found`

**解决**：
```bash
# 检查 ALSA 设备
arecord -l
aplay -l

# 检查 PulseAudio
pulseaudio --check
pulseaudio --start

# 设置默认设备
# 编辑 config/hal.json 的 audio.input_device / output_device
```

### 6.6 Docker 容器无法访问硬件

**症状**：容器内设备文件不存在

**解决**：
```bash
# 确认 docker-compose.yml 中 privileged: true
# 确认设备文件在主机上存在
ls -la /dev/rrc /dev/video0 /dev/snd

# 重启容器
docker compose down && docker compose up -d

# 查看容器日志
docker compose logs -f
```
