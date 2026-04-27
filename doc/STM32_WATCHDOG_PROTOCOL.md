# STM32 硬件看门狗协议契约 (RES-01)

> 文档状态: **DRAFT — FuncID 待固件团队确认**
> 适用范围: AC_FS32 (智巡 ZhiXun) 树莓派 ↔ STM32 控制板
> 实现位置 (host 侧): `src/core/hal/motor_driver.py`
> 配置位置: `config/hal.json` → `motor.watchdog`

---

## 1 背景与动机

主控 Python 进程崩溃 / 卡死 / 被 `kill -9` 之后, STM32 仍然按最后一帧
`PACKET_FUNC_MOTOR` 命令保持电机输出 → 小车失控撞人 / 坠落。

硬件看门狗的职责: **在 host 失联时, 由 STM32 主动把所有执行机构归零并
进入急停闭锁**, 直到 host 恢复并显式握手解除。

---

## 2 帧格式

复用现有协议格式 `0xAA 0x55 FuncID Length Data CRC8`:

| 字节 | 名称       | 值 / 说明                                      |
|------|------------|------------------------------------------------|
| 0    | StartByte1 | `0xAA`                                         |
| 1    | StartByte2 | `0x55`                                         |
| 2    | FuncID     | `0x7F`  (占位; **TBD 与固件确认最终编码**)      |
| 3    | Length     | `0x01`  (Data 段长度 = 1)                      |
| 4    | SubCmd     | 见 §3                                          |
| 5    | CRC8       | 对 `FuncID..Data` 计算的 CRC8 (与现有协议一致) |

> **FuncID 选择说明**: 当前 `PacketFunction` 枚举占用 0..11, 上行解析器以
> `PACKET_FUNC_NONE = 12` 作为合法 FuncID 上界。`0x7F` 远高于该上界, 与
> 现有上报通道无冲突, 同时避开 `0xAA / 0x55` 起始字节, 便于固件以单一
> `case 0x7F` 分支处理。最终值由固件团队拍板。

## 3 SubCmd 子命令

| SubCmd | 名称        | host → STM32 含义                                  |
|--------|-------------|----------------------------------------------------|
| `0x00` | HEARTBEAT   | 周期性喂狗, 重置 STM32 watchdog 计数器             |
| `0x01` | RESET       | 启动握手 / 解除上一次的急停闭锁                    |
| `0x02` | ESTOP       | host 主动急停 (调试 / 紧急按钮 / shutdown 前清理)  |

STM32 → host 方向**无需响应帧** (host 不依赖 STM32 ack 决定下一次喂狗)。

---

## 4 时序契约

| 项目                  | 取值                  | 说明                                       |
|-----------------------|-----------------------|--------------------------------------------|
| host 喂狗周期         | **200 ms ± 50 ms**    | `motor.watchdog.interval_ms` 默认 200      |
| STM32 超时阈值        | **500 ms**            | 至少容忍 2 个周期的偶发抖动                |
| host 启动握手         | RESET 帧 1 次         | 在第一个 HEARTBEAT 之前发送                |
| 连续失败错误阈值      | 5 次                  | host 端连续写入失败发布 SubsystemErrorEvent |
| 看门狗激活后空闲帧    | 即使无电机指令也喂狗   | 不允许"空闲就停喂狗"                       |

---

## 5 STM32 端急停定义 (固件实现要点)

收到超时事件时, **必须**在一个控制周期内完成以下动作 (顺序不限):

1. 所有 4 路电机 PWM/Duty 立即归零 (建议同时拉低使能脚)
2. 所有总线舵机发送 `BUS_SERVO_STOP`
3. 所有 PWM 舵机停在当前位置 (不要突然回中, 否则可能损坏机械)
4. 蜂鸣器短鸣 1 秒 (1 kHz, 单次) 提示外部观察者
5. 红色 RGB LED 进入 0.5 Hz 闪烁, 直到收到 RESET 帧
6. 设置内部状态 `estop_latched = true`; 在该状态下:
   - **拒绝**所有 `PACKET_FUNC_MOTOR / PACKET_FUNC_PWM_SERVO / PACKET_FUNC_BUS_SERVO` 帧
   - 仅响应 `PACKET_FUNC_WATCHDOG` (任意 SubCmd) 与 `PACKET_FUNC_OLED / RGB / BUZZER / LED`

## 6 启动握手 / Recovery

```
host 启动                                           STM32
   │                                                  │
   │ ── RESET (FuncID=0x7F SubCmd=0x01) ─────────►   │  estop_latched := false
   │                                                  │  停止蜂鸣 / LED 闪烁
   │ ── HEARTBEAT 每 200 ms ───────────────────►     │  reset wd_counter
   │                                                  │
   │ (host 崩溃, 不再发送)                            │  wd_counter > 500ms
   │                                                  │  → enter ESTOP
   │                                                  │
   │ host 重启                                        │
   │ ── RESET ─────────────────────────────────►     │  解除 ESTOP
   │ ── HEARTBEAT … ───────────────────────────►     │
```

> RESET 帧在任何状态下都被接受, 是 host 唯一的"自救通道"。

---

## 7 Host 侧实现摘要 (本仓库)

| 项目                | 位置                                               |
|---------------------|----------------------------------------------------|
| 喂狗 API            | `MotorDriver.feed_watchdog(sub_cmd)`               |
| 启停 API            | `MotorDriver.start_watchdog() / stop_watchdog()`   |
| 喂狗线程            | `MotorDriver._watchdog_feeder_loop`                |
| 配置注入            | `MotorDriver.configure_watchdog(...)`              |
| 运行时句柄注入      | `MotorDriver.attach_runtime(event_bus, state_store)` |
| 自动启动            | `MainController._setup_motor_watchdog()`           |
| 关闭顺序            | `MainController.stop()` → `motor.stop_watchdog()` → `motor.close()` |
| 状态键              | `hal.motor_driver.watchdog_active / _last_feed_ts / _fail_count` |
| 错误事件            | `SubsystemErrorEvent(error_code="HAL_WD_FAIL")`    |

## 8 配置示例 (`config/hal.json`)

```json
{
  "motor": {
    "watchdog": {
      "enabled": true,
      "interval_ms": 200,
      "max_failures": 5,
      "funcid": 127
    }
  }
}
```

Windows 开发机如不希望干扰调试, 可设 `"enabled": false`。

---

## 9 未解决项 (待与固件团队确认)

- [ ] **FuncID 最终值**: 当前占位 `0x7F`, 需固件回复; 固化后同步更新
      `PacketFunction.PACKET_FUNC_WATCHDOG` 与 `hal.json`。
- [ ] STM32 端是否需要额外发送 ESTOP 状态上报帧? 当前 host 不依赖。
- [ ] 急停时蜂鸣器 / LED 的精确参数 (频率 / 占空比) 由固件决定。
- [ ] 是否需要把 RESET 帧设计为带 nonce 的握手以防误触? (后续版本)

---

## 10 变更记录

| 版本  | 日期       | 说明                                      |
|-------|------------|-------------------------------------------|
| 0.1.0 | 2026-04-30 | 初稿; FuncID=0x7F 占位; host 侧已实现     |
