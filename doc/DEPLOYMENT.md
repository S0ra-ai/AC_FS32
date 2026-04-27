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

# 测试平台
AC_FS32_PLATFORM=test docker compose up -d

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

## 4. CLI 命令行参考

### 4.1 运行模式

| 命令 | 说明 |
|------|------|
| `uv run python src/main.py` | 正常运行模式 — 完整启动硬件、子模块、事件循环 |
| `uv run python src/main.py --init` | 首次初始化 — 下载 AI 模型、检查 11 个依赖包、验证模型完整性 |
| `uv run python src/main.py --init --enable-reset-env` | 初始化 + 重置 `.env` 导入 — 强制从 `.env` 重新读取配置 |
| `uv run python src/main.py --test tts` | 测试语音合成 — 播放测试短语，验证 TTS 链路 |
| `uv run python src/main.py --test asr` | 测试语音识别 — 录音并识别，验证 ASR 链路 |
| `uv run python src/main.py --test controller` | 测试底盘控制 — 前进/后退/左转/右转各 1.5s |
| `uv run python src/main.py --test all` | 全部测试 — 依次执行 tts → asr → controller |

### 4.2 首次部署流程

```bash
# 1. 安装依赖
uv sync

# 2. 配置环境
cp .env.example .env && vim .env

# 3. 配置平台类型
vim config/system.json          # platform.type: 0=测试, 1=小车

# 4. 首次初始化（下载模型、验证依赖）
uv run python src/main.py --init

# 5. 硬件功能测试
uv run python src/main.py --test all

# 6. 正式启动
uv run python src/main.py
```

### 4.3 平台类型配置

通过 `config/system.json` 的 `platform.type` 字段或环境变量 `AC_FS32_PLATFORM` 设置：

| 值 | 环境变量值 | 平台 | 说明 |
|----|-----------|------|------|
| 0 | `test` | 测试平台 | Windows 开发环境，跳过电机初始化 |
| 1 | `car` | 小车 | Ackermann 四轮底盘 |
> 历史 `dog` 平台和 PuppyFit 业务线已迁入 `bak/puppy/ac_fs32/`，当前部署文档仅覆盖 `car` / `test`。

### 4.4 监控服务

嵌入式 MonitorAPI 提供实时系统监控，需在 `config/system.json` 中启用：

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

启用后访问 `http://<robot-ip>:9090` 即可打开 7 页 Web 控制面板：

### 4.5 RES-08 离线模式与本地降级

`resilience.offline_mode` 默认启用。机器人侧持续跟踪 `backend` / `mqtt` / `ws` 三类后端连通性；当所有链路超过 `timeout_seconds`（默认 30 秒）无有效心跳或连接时：

- 设置 `system.offline=true`、`system.connectivity=offline`，并发布 `ConnectivityStatusEvent`；
- 通过 RES-03 切入 `DEGRADED`，保留 HAL、底盘控制、急停、安全/避障等本地链路，不主动进入 `SAFE`；
- 将离线期间的轻量事件与 INFO+ 日志摘要写入固定大小内存 ring buffer；
- 如 `persist_enabled=true`，同步缓存到 `logs/offline-buffer.jsonl`（或 `cache_file` 配置路径）。

后端恢复时，发布 `ConnectivityStatusEvent(status=online)`，并尝试通过 MQTT `events/offline-buffer` topic replay 缓冲摘要。若 MQTT/backend hook 不可用，不会伪造成功；`system.offline_buffer.flush_pending=true` 且文件缓存继续保留，便于运维手动收集。

可由后端/通信模块发布 `ConnectivityHeartbeatEvent(channel="backend"|"mqtt"|"ws", connected=True)` 刷新心跳；MQTT 子模块的 `MqttConnectedEvent` / `MqttDisconnectedEvent` 会被自动识别。

```json
{
  "resilience": {
    "offline_mode": {
      "enabled": true,
      "timeout_seconds": 30,
      "check_interval_seconds": 1,
      "monitored_channels": ["backend", "mqtt", "ws"],
      "buffer_max_records": 500,
      "persist_enabled": true,
      "cache_file": "logs/offline-buffer.jsonl"
    }
  }
}
```

| 页面 | 功能 |
|------|------|
| 仪表盘 | 事件统计、CPU/内存/运行时长 |
| 事件流 | 实时事件推送 + 订阅关系 |
| 数据管线 | StreamChannel + DataBuffer 状态 |
| 状态 | StateStore 键值对浏览 |
| 模块 | 子模块启停控制 |
| 控制 | 方向控制、外设、预制指令、事件发布 |
| 硬件 | HAL 设备状态面板 |

### 4.5 RES-02 软件 Liveness 看门狗

RES-02 在核心层新增 `WatchdogService`，用于检测“子模块线程卡死 / 停止推进但未抛异常”的故障。主控启动后会创建软件看门狗服务；子模块加载成功后按模块名注册，关闭或热重载时注销。

配置位于 `config/system.json` 的 `resilience.watchdog`：

```json
{
  "resilience": {
    "watchdog": {
      "enabled": false,
      "heartbeat_interval_seconds": 5,
      "timeout_seconds": 15,
      "check_interval_seconds": 1
    }
  }
}
```

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用软件看门狗；默认关闭，生产启用前需确认关键子模块已定期 heartbeat |
| `heartbeat_interval_seconds` | 建议子模块心跳周期 |
| `timeout_seconds` | 超过该时间未收到心跳即判定 liveness timeout |
| `check_interval_seconds` | 后台监控线程扫描周期 |

故障路径：
1. 子模块长循环可主动调用 `self.tick_heartbeat()`（或别名 `self.heartbeat()`）。
2. EventBus 对属于 `SubModule` 的 bound handler 分发完成后，会自动 tick 一次。
3. `WatchdogService` 发现超时后发布 `FatalSubsystemErrorEvent(error_code="RES_WD_TIMEOUT")`。
4. `MainController` 复用既有 fatal error monitor：记录日志、尝试错误播报/后端上报，并走系统重启路径。

> 注意：软件看门狗不同于 RES-01 STM32 硬件看门狗。RES-01 保护“Python 进程崩溃后电机继续按旧速度运行”；RES-02 保护“进程仍在但子模块不再推进”。启用 RES-02 前，应为关键 worker loop 增加 `tick_heartbeat()`，否则纯空闲且无事件处理的旧模块可能被误判。

### 4.6 RES-03 三级降级模式（Safe Mode）

系统通过 `system.mode` 状态键暴露当前运行模式，并在模式变化时发布
`SystemModeChangeEvent(old_mode, new_mode, reason, source)`。默认策略在
`config/system.json -> resilience.safe_mode` 中配置。

| 模式 | 触发条件 | 允许运行内容 | 自动动作 |
|------|----------|--------------|----------|
| `NORMAL` | 启动默认模式 | 所有已启用子模块 | 正常启动硬件、子模块和监控 |
| `DEGRADED` | fatal 累计达到 `degraded_after_fatal_count` | 核心控制、通信、监控、急停链路 | 跳过/停止建图、SLAM、语音重负载、感知跟随等高风险或可选模块 |
| `SAFE` | fatal 累计达到 `safe_after_fatal_count`，或继续出现严重 liveness 故障 | 心跳、监控/通信、急停与电机安全停机路径 | 立即发布底盘急停/停止事件，向 MotorDriver 下发零速/零占空比，停止硬件看门狗（若可用），抑制 fatal 重启循环 |

示例配置：

```json
{
  "resilience": {
    "safe_mode": {
      "enabled": true,
      "degraded_after_fatal_count": 2,
      "safe_after_fatal_count": 4,
      "safe_stop_on_enter": true
    }
  }
}
```

运维注意事项：

- `SAFE` 模式下不允许普通运动指令恢复运动，只保留显式急停/安全中位路径。
- 进入 `SAFE` 后应先排查 fatal 日志和 watchdog stale 来源，再重启进程或清理故障模块。
- 如需保留特定通信模块，可追加到 `safe_allowed_modules`；如需在 `DEGRADED` 停止更多工作负载，可追加到 `degraded_disabled_modules`。

<<<<<<< HEAD
### 4.7 RES-06 远程救援通道

RES-06 允许运维在车端故障时通过 MQTT 下发受认证的救援命令。车端只处理 `RemoteRescueCommandEvent`，并对每条命令发布 `RemoteRescueResultEvent`；MQTT 子模块会把结果发布到 `ac_fs32/{device_id}/rescue/result`。

支持命令：

| command/op | 参数 | 行为 |
|------|------|------|
| `get_logs` | `max_bytes`, `max_lines`, `max_files`, `file` | 拉取最近日志，受大小/行数限制，并遮蔽 token/password/secret/api_key 等明显敏感字段 |
| `dump_state` | 无 | 返回 `StateStore` 快照、`system.mode`、子模块状态和 HAL 可用性 |
| `restart_module` | `module` 或 `module_name` | 发布 `SubmoduleReloadRequestEvent`，复用主控热重载路径 |
| `full_restart` | `timeout` | 发布优雅 `SystemShutdownRequestEvent`；生产环境应由 systemd/Docker/进程管理器拉起新进程 |
| `enter_safe_mode` | 无 | 切换到 `SAFE`，触发 RES-03 安全停机收敛 |
| `exit_degraded` | 无 | 从 `DEGRADED/SAFE` 显式切回 `NORMAL`（仅在现场风险已排除后使用） |

配置位于 `config/system.json -> resilience.remote_rescue`。默认 `enabled=true` 但 `shared_secret` 留空，因此会拒绝所有命令；生产部署必须通过环境变量 `AC_FS32_REMOTE_RESCUE_SECRET` 或配置文件注入共享密钥。
=======
### 4.7 RES-07 ResourceGuard 资源监控守护

`ResourceGuard` 是核心层后台线程，按 `config/system.json -> resilience.resource_guard` 周期采集 CPU 温度、内存、磁盘和电池状态，并通过 `ResourceSnapshotEvent` / `ResourceWarningEvent` / `ResourceActionEvent` 暴露结果。默认关闭，实车部署建议开启。

关键策略：

| 资源 | 默认阈值 | 动作 |
|------|----------|------|
| CPU 温度 | `>75°C` | 发布告警并请求 `DEGRADED` |
| CPU 温度 | `>85°C` | 发布严重告警并请求 `SAFE`，复用 RES-03 急停路径 |
| 内存 | `>85%` | 调用 `gc.collect()` 并发布告警/动作事件 |
| 磁盘 | `>90%` | 设置 `resource.log_heavy_paused=true`，发布暂停日志密集任务动作，并按安全策略清理旧日志 |
| 电池 | `<15%` | 若返航能力可用则发布 `ResourceReturnHomeRequestEvent`，否则请求 `DEGRADED` |
| 电池 | `<8%` | 请求 `SAFE` |

示例配置：
>>>>>>> origin/feature/zhixun-res-07-resource-guard

```json
{
  "resilience": {
<<<<<<< HEAD
    "remote_rescue": {
      "enabled": true,
      "auth": {
        "mode": "shared_secret",
        "shared_secret": "",
        "max_clock_skew_seconds": 300
      },
      "log_limits": {"max_bytes": 65536, "max_lines": 500, "max_files": 3}
=======
    "resource_guard": {
      "enabled": true,
      "check_interval_seconds": 10,
      "cpu_temp_degraded_c": 75,
      "cpu_temp_safe_c": 85,
      "memory_warning_percent": 85,
      "disk_warning_percent": 90,
      "battery_low_percent": 15,
      "battery_safe_percent": 8
>>>>>>> origin/feature/zhixun-res-07-resource-guard
    }
  }
}
```

<<<<<<< HEAD
MQTT 命令 topic 复用现有控制 topic：`ac_fs32/{device_id}/control`。救援 payload 示例：

```json
{
  "op": "dump_state",
  "command_id": "res-001",
  "remote_rescue": true,
  "operator_id": "ops-user",
  "params": {},
  "auth": {
    "mode": "shared_secret",
    "timestamp": 1714200000.0,
    "nonce": "unique-random",
    "signature": "hmac-sha256-hex"
  }
}
```

签名明文为按键排序 JSON：`command`、`command_id`、`device_id`、`nonce`、`params`、`timestamp`。后端可使用 `backend.control.command_builder.CommandBuilder.build_remote_rescue_command(..., shared_secret=...)` 生成同一格式。审计日志通过 `RemoteRescue.audit` logger 记录“收到/成功/失败”，禁止把未认证命令当作成功。
=======
平台说明：Linux 优先读取 `/sys/class/thermal` 温度，Windows/开发机在安装 `psutil` 时使用其安全 fallback；电池通过 HAL `motor_driver.get_battery()` 读取，缺失时保持未知，不会误触发 SAFE。
>>>>>>> origin/feature/zhixun-res-07-resource-guard

### 4.8 BE-06 Compute Worker

后端建图 / 自主任务不在 FastAPI 请求处理线程中执行长耗时计算。`/api/maps/{device_id}/sessions` 只创建建图会话和 `compute_mapping_jobs` 队列记录，实际处理由 compute worker 轮询数据库完成。

推荐以独立进程运行：

```bash
uv run python scripts/run_compute_worker.py
```

Windows PowerShell：

```powershell
uv run python scripts\run_compute_worker.py
```

可选参数：

| 参数 | 说明 |
|------|------|
| `--once` | 只处理一个 queued job 后退出，适合 CI / smoke |
| `--recover-only` | 只执行中断任务恢复 |
| `--cleanup-orphans` | 启动前清理过期本地孤儿 artifact |

环境变量：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `COMPUTE_WORKER_AUTOSTART` | `false` | 是否随 FastAPI lifespan 启动内嵌 worker 线程；多 API 副本生产环境建议保持关闭 |
| `COMPUTE_WORKER_POLL_INTERVAL_SECONDS` | `2.0` | worker 空闲轮询间隔 |
| `COMPUTE_WORKER_CLAIM_TIMEOUT_SECONDS` | `900` | 运行态任务中断恢复阈值 |
| `COMPUTE_WORKER_ARTIFACT_DIR` | `data/artifacts` | COS 未启用时的本地 artifact 目录 |
| `COMPUTE_WORKER_SIMULATED_SECONDS` | `0.0` | 开发 smoke 用模拟耗时 |

worker 启动时会恢复超时停留在 `running` / `uploading_artifact` 的任务为 `failed`。默认 no-op 处理器只生成 JSON manifest 用于验证队列、artifact 与 checksum 链路，不声明真实 SLAM 建图成功；生产接入真实算力时应替换 `backend.compute_worker.ComputeWorker._process_job()` 中的 payload 生成逻辑。

---

## 5. 硬件配置

### 5.1 udev 规则安装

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

### 5.2 串口权限

将用户加入 `dialout` 组以获取串口访问权限：

```bash
sudo usermod -aG dialout $USER

# 注销并重新登录以生效
```

### 5.3 摄像头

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

### 5.4 音频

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

## 6. 生产环境配置

### 6.1 配置文件调整

#### config/system.json

```json
{
  "platform": {
    "type": 1               // 1=小车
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

### 6.2 日志配置

- 生产环境日志级别设为 `INFO`
- 日志文件保存在 `logs/` 目录
- 建议配置 logrotate 定期清理日志

### 6.3 自动重启 / 进程守护 (RES-04)

针对 **SIGKILL / OOM-Killer / 段错误等无法被 Python 自身捕获的崩溃**，必须由系统级守护重新拉起主控。本仓库提供两套现成方案：

| 平台 | 方案 | 入口脚本 |
|------|------|---------|
| Linux / 树莓派 (生产) | **systemd unit** `zhixun-robot.service` | `scripts/systemd/install.sh` |
| Linux (可选) | **watchdog timer** + `/health` 健康巡检 | `scripts/systemd/zhixun-watchdog.{timer,service}` |
| Windows (开发) | **NSSM** 注册为 Windows 服务 | `scripts/windows/install-nssm.ps1` |

> 旧的 `scripts/ac_fs32.service` 模板保留用于历史 Docker / 单文件场景，新部署请使用 `scripts/systemd/`。

#### 6.3.1 Linux systemd 部署（推荐）

**前置准备**（一次性）：

```bash
# 1. 创建运行账户 (默认 zhixun, 不存在则手动建)
sudo useradd -m -s /bin/bash zhixun
sudo usermod -aG dialout,audio,video zhixun

# 2. 把代码部署到 /opt/zhixun/AC_FS32 (路径可改, 改后需同步修改 .service)
sudo mkdir -p /opt/zhixun
sudo chown zhixun:zhixun /opt/zhixun
sudo -u zhixun git clone <repo-url> /opt/zhixun/AC_FS32
cd /opt/zhixun/AC_FS32
sudo -u zhixun uv sync   # 安装依赖到 .venv

# 3. uv 路径必须为 /usr/local/bin/uv 或修改 .service 中的 ExecStart
which uv   # 若不在 /usr/local/bin/uv, 用 sudo cp 或软链
```

**一键安装服务**：

```bash
sudo bash scripts/systemd/install.sh
# 默认账户为 zhixun; 若使用 Pi 默认账户:
sudo ZHIXUN_USER=pi bash scripts/systemd/install.sh
```

脚本完成后会自动 enable + start `zhixun-robot.service` 与 `zhixun-watchdog.timer`。

**关键策略**（详见 `scripts/systemd/zhixun-robot.service`）：

| 配置 | 值 | 说明 |
|------|----|----|
| `Restart` | `always` | 任何退出（含 SIGKILL）都重启 |
| `RestartSec` | `5` | 崩溃后 5 秒拉起 |
| `StartLimitBurst` | `10` | 5 分钟内最多重启 10 次 |
| `StartLimitIntervalSec` | `300` | 防爆死循环窗口 |
| `TimeoutStopSec` | `15` | 给 MainController.shutdown() 15 秒优雅停车 |
| `KillMode` | `mixed` | 主进程 SIGTERM, 残余子进程 SIGKILL |
| `StandardOutput/Error` | `append:/var/log/zhixun/*.log` | 持久化日志（同时也进 journald） |
| `Environment` | `AC_FS32_PROFILE=production` | 生产环境标识 |

**常用命令**：

```bash
# 状态 / 日志
systemctl status zhixun-robot
journalctl -u zhixun-robot -f
journalctl -u zhixun-robot --since "10 minutes ago"

# 手动拉起 / 停止 / 重启
sudo systemctl restart zhixun-robot
sudo systemctl stop    zhixun-robot

# 卸载
sudo bash scripts/systemd/uninstall.sh
```

#### 6.3.2 健康检查端点契约

`zhixun-watchdog.timer` 每 60 秒触发一次 `scripts/systemd/healthcheck.sh`，对主控的 Monitor `/health` 端点发起 HTTP 探测，连续失败 3 次后由脚本调用 `systemctl restart` 拉起服务。

**端点契约**（实现归 RES-02 Monitor API 完成）：

| 项 | 取值 |
|----|------|
| 默认 URL | `http://127.0.0.1:9090/health`（`config/system.json` `monitor.port`） |
| Method | `GET` |
| 鉴权 | 不要求（loopback only） |
| 成功响应 | HTTP `200` + `application/json`，body 含 `{"status": "ok", "uptime_s": <float>, "submodules": {...}}` |
| 失败响应 | 任意非 `200` 或连接拒绝/超时 |
| 超时阈值 | 5 秒 |

**当前状态**：`/health` 端点尚未实现（待 RES-02），`healthcheck.sh` 默认 `GRACE_MODE=1` 仅记录日志，**不**真的重启服务。RES-02 落地后改为 `GRACE_MODE=0` 即生效：

```bash
# RES-02 完成后, 编辑 zhixun-watchdog.service 加上:
#   Environment=GRACE_MODE=0
sudo systemctl daemon-reload
sudo systemctl restart zhixun-watchdog.timer
```

#### 6.3.3 Windows 开发机部署（NSSM）

仅用于开发联调；生产请用 Linux systemd。

**前置**：手动下载 [NSSM 2.24](https://nssm.cc/download)，把 `win64\nssm.exe` 拷贝到 `C:\Windows\System32\` 或加入 `PATH`。

```powershell
# 管理员 PowerShell
cd E:\Project\AC_FS32
.\scripts\windows\install-nssm.ps1 -ProjectDir E:\Project\AC_FS32

# 检查
sc query ZhiXunRobot
Get-Content .\logs\service\stdout.log -Wait -Tail 50

# 卸载
nssm stop   ZhiXunRobot
nssm remove ZhiXunRobot confirm
```

NSSM 配置等价映射：`AppRestartDelay=5000` ↔ `RestartSec=5`，`AppStopMethodConsole=15000` ↔ `TimeoutStopSec=15`，`AppExit=Default Restart` ↔ `Restart=always`。

#### 6.3.4 升级流程（占位）

OTA / 远程升级方案在 RES-10 中规划，初期建议人工：

```bash
sudo systemctl stop zhixun-robot
cd /opt/zhixun/AC_FS32
sudo -u zhixun git pull
sudo -u zhixun uv sync
sudo systemctl start zhixun-robot
```

#### 6.3.5 验收清单（RES-04）

- [x] `kill -9 <main_pid>` 后 5 秒内 systemd 自动拉起新进程
- [x] 5 分钟内连续崩溃 ≥10 次后服务进入 `failed` 状态，停止重启
- [x] `systemctl stop zhixun-robot` 触发 SIGTERM，MainController 有 15 秒优雅停车窗口
- [x] 日志同时进入 `journalctl -u zhixun-robot` 与 `/var/log/zhixun/*.log`
- [x] Windows NSSM 等价方案存在

---

## 7. 故障排查

### 7.1 串口无权限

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

### 7.2 摄像头未检测到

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

### 7.3 模块加载失败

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

### 7.4 LiDAR 连接异常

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

### 7.5 音频设备问题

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

### 7.6 Docker 容器无法访问硬件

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
