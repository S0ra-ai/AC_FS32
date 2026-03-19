# STM32 固件协议参考手册
## STM32F407 硬件串口协议控制器

> 本文档是 AC_FS32 项目 HAL 层与 STM32 控制板通信的唯一协议参考。
> 合并自原始协议分析、快速参考与硬件探索文档，消除重复内容。

---

## 1. 串口通信配置

| 参数 | 值 | 说明 |
|------|-----|------|
| 接口 | UART1 | STM32 PA9(TX) / PA10(RX) |
| 波特率 | **1000000** (1 Mbps) | 项目实际使用值（见 `motor_driver.py`） |
| 数据位 | 8 | |
| 停止位 | 1 | |
| 校验位 | None | |
| 流控 | None | |
| DMA | RX 使用 DMA + 环形缓冲区 | lwrb 库实现 |

> **注意**: 固件源码中 UART1 初始化默认值为 115200，但项目实际配置为 1000000 baud。

---

## 2. 帧格式与校验

### 2.1 帧结构

所有命令和响应使用统一帧格式：

| 字节索引 | 0 | 1 | 2 | 3 | 4..N | N+1 |
|----------|-------|-------|------------|------------|-----------|------|
| 内容 | 0xAA | 0x55 | FUNC_ID | DATA_LEN | DATA[] | CRC8 |
| 名称 | 帧头1 | 帧头2 | 功能 ID | 数据长度 | 数据载荷 | 校验和 |

- **帧头**: `0xAA 0x55`（固定，2 字节）
- **功能 ID**: 命令类别（0-11），决定命令处理函数
- **数据长度**: 数据字节数（0-256）
- **数据**: 命令特定载荷
- **CRC8**: 校验范围为 `FUNC_ID + DATA_LEN + DATA`
- **最大载荷**: 256 字节/帧

### 2.2 CRC8 算法

多项式: `0x07`，初始值: `0x00`，最终异或: `0x00`

```c
uint8_t crc8(uint8_t *buf, int len) {
    uint8_t crc = 0;
    for (int i = 0; i < len; i++) {
        crc ^= buf[i];
        for (int j = 0; j < 8; j++) {
            crc = (crc << 1) ^ ((crc & 0x80) ? 0x07 : 0);
        }
    }
    return crc;
}

// 校验范围: function_id(1B) + data_length(1B) + data(N bytes)
```

### 2.3 多字节编码

所有多字节数值使用 **little-endian** 格式：

| 数据类型 | 值 | 十六进制 | 编码格式 |
|----------|------|----------|----------|
| Float | 1.0 | `0x00 0x00 0x80 0x3F` | IEEE 754 单精度, LE |
| Float | 500.0 | `0x00 0x00 0xFA 0x43` | IEEE 754 单精度, LE |
| Uint16 | 300 | `0x2C 0x01` | LSB 在前 |
| Uint16 | 2000 | `0xD0 0x07` | LSB 在前 |

### 2.4 帧解析状态机

固件使用 6 状态状态机解析接收帧（详见 [状态机图](diagrams/protocol_state_machine.svg)）：

| 当前状态 | 条件 | 下一状态 |
|----------|------|----------|
| IDLE | 收到 `0xAA` | STARTBYTE1_FOUND |
| STARTBYTE1_FOUND | 收到 `0x55` | STARTBYTE2_FOUND |
| STARTBYTE2_FOUND | 读取 FUNC_ID | FUNC_READ |
| FUNC_READ | 读取 DATA_LEN | LENGTH_READ |
| LENGTH_READ | 逐字节读取数据 | CHECKSUM_READ |
| CHECKSUM_READ | CRC 校验通过 | 调用处理函数 → IDLE |
| CHECKSUM_READ | CRC 校验失败 | 丢弃帧 → IDLE |

---

## 3. 功能 ID 一览

| ID | 常量名 | 功能 | 数据方向 | 上报周期 |
|----|--------|------|----------|----------|
| 0 | PACKET_FUNC_SYS | 电池电压 / 低压报警 | 双向 | 每 1000ms |
| 1 | PACKET_FUNC_LED | LED 闪烁控制 | Host→Device | — |
| 2 | PACKET_FUNC_BUZZER | 蜂鸣器控制 | Host→Device | — |
| 3 | PACKET_FUNC_MOTOR | 编码电机控制 (4 路) | Host→Device | — |
| 4 | PACKET_FUNC_PWM_SERVO | PWM 舵机控制 (1-4) | 双向 | 按请求 |
| 5 | PACKET_FUNC_BUS_SERVO | 总线舵机 (LX 协议) | 双向 | 按请求 |
| 6 | PACKET_FUNC_KEY | 按键事件 | Device→Host | 按下时 |
| 7 | PACKET_FUNC_IMU | 6 轴 IMU 数据 | Device→Host | 每 10ms |
| 8 | PACKET_FUNC_GAMEPAD | 手柄输入（已禁用） | — | — |
| 9 | PACKET_FUNC_SBUS | SBUS 接收器（部分实现） | — | — |
| 10 | PACKET_FUNC_OLED | OLED 显示控制 | Host→Device | — |
| 11 | PACKET_FUNC_RGB | RGB 灯带控制 | Host→Device | — |

---

## 4. 电机控制 (FUNC_ID=3)

### 4.1 子命令

| Cmd | 操作 | 载荷格式 |
|-----|------|----------|
| 0x00 | 单电机速度 | `[motor_id:1B][speed:4B float]` (5B) |
| 0x01 | 多电机速度 | `[count:1B][motor_id:1B speed:4B]×N` (1+5N B) |
| 0x02 | 单电机停止 | `[motor_id:1B]` (1B) |
| 0x03 | 多电机停止 | `[motor_mask:1B]` (1B, bit0-3 对应 M0-M3) |
| 0x05 | 电机类型切换 | `[type:1B]` (1B)，切换后影响全部 4 个电机 |

- **Motor ID**: 0-3（共 4 个编码电机）
- **Speed**: -1000.0 ~ +1000.0（映射到 -100% ~ +100% PWM 占空比）
- **控制周期**: 50ms PID 闭环
- **编码器**: 正交编码器 (AB 相)，4x 边沿检测

### 4.2 电机类型参数

| Type | 型号 | 齿轮比 | Ticks/Rev | 最大 RPS | PID Kp/Ki/Kd | 用途 |
|------|------|--------|-----------|----------|--------------|------|
| 0 | JGB520 | 90:1 | 3960 | 1.5 | 63.0/2.6/2.4 | 标准坦克 |
| 1 | JGB37 | 45:1 | 1980 | 3.0 | 40.0/2.0/2.0 | 中速 |
| 2 | JGA27 | 20:1 | 1040 | 6.0 | -36.0/-1.0/-1.0 | 高速 |
| 3 | JGB528 | 131:1 | 5764 | 1.1 | 300.0/2.0/12.0 | 高扭矩 |

编码器计数公式：11 脉冲/转 × 4 边沿 (AB 相上升+下降) × 齿轮比 = Ticks/Rev

### 4.3 协议示例

设置电机 0 速度为 50% (500.0)：

| 字节 | 十六进制 | 说明 |
|------|----------|------|
| 0-1 | `AA 55` | 帧头 |
| 2 | `03` | FUNC_ID (电机) |
| 3 | `05` | 数据长度 (5 字节) |
| 4 | `00` | 子命令 (单电机速度) |
| 5 | `00` | Motor ID (0) |
| 6-9 | `00 00 FA 43` | Float 500.0 (LE) |
| 10 | CRC8 | 校验和 |

---

## 5. PWM 舵机控制 (FUNC_ID=4)

### 5.1 子命令

| Cmd | 操作 | 载荷格式 |
|-----|------|----------|
| 0x01 | 多舵机位置 | `[duration:2B LE][count:1B][servo_id:1B pulse:2B LE]×N` |
| 0x03 | 单舵机位置 | `[duration:2B LE][servo_id:1B][pulse:2B LE]` (6B) |
| 0x05 | 读取位置 | `[servo_id:1B]` → 返回当前脉宽 |
| 0x07 | 设置偏移 | `[servo_id:1B][offset:1B signed]` (-128~+127) |
| 0x09 | 读取偏移 | `[servo_id:1B]` → 返回当前偏移 |

### 5.2 参数

- **Servo ID**: 1-4（板载 4 路 PWM 舵机，TIM5 PH12-PH15）
- **脉宽范围**: 500-2500 μs（1500 = 中位/0°）
- **Duration**: 运动时间 0-65535 ms（uint16_t LE）
- **偏移量**: -128 ~ +127（微调校准）
- **PWM 频率**: 50 Hz（标准舵机协议）

---

## 6. 总线舵机控制 (FUNC_ID=5)

### 6.1 LX Bus 协议

总线舵机使用独立的 LX Bus 协议（区别于主帧格式），通过 UART3 半双工通信，由 STM32 转发：

`[0x55][0x55][servo_id][length][command][args...][checksum]`

Checksum 计算: `~(servo_id + length + command + args...)` (按位取反，取低 8 位)

### 6.2 子命令（18 条）

| Cmd | 操作 | 参数 |
|-----|------|------|
| 0x01 | 设置位置 | `[duration:2B][count:1B][id:1B pos:2B]×N` |
| 0x03 | 停止舵机 | `[count:1B][id...]` |
| 0x05 | 读取位置 | `[servo_id:1B]` → 返回 0-1000 |
| 0x07 | 读取电压 | `[servo_id:1B]` → 返回 mV |
| 0x09 | 读取温度 | `[servo_id:1B]` → 返回 °C |
| 0x0B | 卸载力矩 | `[servo_id:1B]` |
| 0x0C | 加载力矩 | `[servo_id:1B]` |
| 0x0D | 读取负载状态 | `[servo_id:1B]` |
| 0x10 | 写入舵机 ID | `[servo_id:1B][new_id:1B]` |
| 0x12 | 读取舵机 ID | `[servo_id:1B]` |
| 0x20 | 设置偏差 | `[servo_id:1B][deviation:1B]` |
| 0x22 | 读取偏差 | `[servo_id:1B]` |
| 0x24 | 保存偏差 | `[servo_id:1B]` |
| 0x30 | 设置角度限制 | `[servo_id:1B][min:2B][max:2B]` |
| 0x32 | 读取角度限制 | `[servo_id:1B]` |
| 0x34 | 设置电压限制 | `[servo_id:1B][min:2B][max:2B]` |
| 0x36 | 读取电压限制 | `[servo_id:1B]` |
| 0x38 | 设置温度限制 | `[servo_id:1B][limit:1B]` |
| 0x3A | 读取温度限制 | `[servo_id:1B]` |

### 6.3 参数

- **位置范围**: 0-1000（对应 0°-240°）
- **可寻址 ID**: 0-253
- **Duration**: 运动时间（ms）

---

## 7. 传感器数据

### 7.1 IMU (FUNC_ID=7) — QMI8658 6 轴

**自动上报**，周期 10ms（需 `ENABLE_IMU=1`）

载荷（24 字节，6 个 IEEE 754 float，LE）：

```c
struct {
    float accel_x, accel_y, accel_z;  // 加速度 (m/s²)
    float gyro_x, gyro_y, gyro_z;    // 角速度 (rad/s)
}
```

| 参数 | 值 |
|------|-----|
| I2C 地址 | 0x6A (软件 I2C, PB8/PB9) |
| 加速度计范围 | ±8g（可配置） |
| 陀螺仪范围 | ±500°/s（可配置） |
| 更新频率 | 100 Hz (10ms) |

### 7.2 电池电压 (FUNC_ID=0)

**自动上报**，周期 1000ms

```c
// 上报帧 (sub_cmd=0x04)
struct { uint8_t sub_cmd; uint16_t voltage; }  // voltage 单位: mV (LE)

// 设置低压报警 (sub_cmd=0x01)
struct { uint8_t cmd; uint16_t limit; }  // 默认 6300mV
```

- 电压范围：0-20V（11x 分压器，100kΩ + 10kΩ，ADC1 PC0）
- ADC 计算：`voltage = 1210 / vref_count * adc_count * 11`
- 低压报警：电压低于阈值持续 10 秒后触发连续蜂鸣
- 低通滤波：`battery_volt = battery_volt * 0.95 + volt * 0.05`

### 7.3 按键事件 (FUNC_ID=6)

**自动上报**（按下时触发）

```c
struct { uint8_t key_id; uint8_t event; }  // key_id: 0/1, event: 0=CLICK
```

- 2 个物理按键 (PE0, PE1)
- 20ms 轮询消抖

### 7.4 手柄输入 (FUNC_ID=8)

**已禁用**（Lite 版本移除 USB Host 功能）

### 7.5 SBUS 接收器 (FUNC_ID=9)

**部分实现**，代码存在但未充分测试。返回 16 通道值。

---

## 8. 外设控制

### 8.1 LED 控制 (FUNC_ID=1)

```c
struct {
    uint8_t led_id;      // 1 或 2
    uint16_t on_time;    // 亮灯时间 ms (LE)
    uint16_t off_time;   // 灭灯时间 ms (LE)
    uint16_t repeat;     // 重复次数，0=无限 (LE)
}  // 共 7 字节
```

示例 — LED 1 亮 500ms 灭 500ms 重复 3 次：

| 字节 | 十六进制 | 说明 |
|------|----------|------|
| 0-1 | `AA 55` | 帧头 |
| 2 | `01` | FUNC_ID (LED) |
| 3 | `07` | 数据长度 (7 字节) |
| 4 | `01` | LED ID (1) |
| 5-6 | `F4 01` | on_time 500ms (LE) |
| 7-8 | `F4 01` | off_time 500ms (LE) |
| 9-10 | `03 00` | repeat 3 次 (LE) |
| 11 | CRC8 | 校验和 |

### 8.2 蜂鸣器 (FUNC_ID=2)

```c
struct {
    uint16_t freq;       // 频率 Hz (LE)
    uint16_t on_time;    // 响铃时间 ms (LE)
    uint16_t off_time;   // 静音时间 ms (LE)
    uint16_t repeat;     // 重复次数 (LE)
}  // 共 8 字节
```

示例 — 2000Hz 响 100ms 停 100ms 重复 2 次：

| 字节 | 十六进制 | 说明 |
|------|----------|------|
| 0-1 | `AA 55` | 帧头 |
| 2 | `02` | FUNC_ID (蜂鸣器) |
| 3 | `08` | 数据长度 (8 字节) |
| 4-5 | `D0 07` | freq 2000Hz (0x07D0, LE) |
| 6-7 | `64 00` | on_time 100ms (LE) |
| 8-9 | `64 00` | off_time 100ms (LE) |
| 10-11 | `02 00` | repeat 2 次 (LE) |
| 12 | CRC8 | 校验和 |

### 8.3 RGB 灯带 (FUNC_ID=11) — WS2812B

```c
struct {
    uint8_t cmd;         // 固定 0x00
    uint8_t pixel_num;   // 像素数量 (1-2)
    struct {
        uint8_t pixel_index;  // 像素索引 0-1
        uint8_t r, g, b;     // RGB 颜色 0-255
    } pixels[];
}  // 共 2+4N 字节
```

- 2 个 WS2812B 可寻址 RGB LED
- 24-bit 全彩（1670 万色）
- SPI1 接口 (PA5-PA7)，编码: CODE0=0xC0, CODE1=0xF8

### 8.4 OLED 显示 (FUNC_ID=10) — SSD1306

| Cmd | 操作 | 载荷 |
|-----|------|------|
| 0x01 | 设置 SSID | `[0x01][length:1B][string...]` |
| 0x02 | 设置 IP | `[0x02][length:1B][string...]` |

- 分辨率：128×64，接口：I2C1 (PB6/PB7)，地址 0x3C
- 库：U8G2

---

## 9. 命令速查表

### 电机 (Func 3)

| 子命令 | 操作 | 载荷格式 |
|--------|------|----------|
| `0x00` | 单电机速度 | `[motor_id:1B][speed:4B float]` |
| `0x01` | 多电机速度 | `[count:1B][id+speed × N]` |
| `0x02` | 单电机停止 | `[motor_id:1B]` |
| `0x03` | 多电机停止 | `[mask:1B, bits 0-3]` |
| `0x05` | 类型切换 | `[type:1B: 0=JGB520, 1=JGB37, 2=JGA27, 3=JGB528]` |

### PWM 舵机 (Func 4)

| 子命令 | 操作 | 载荷格式 |
|--------|------|----------|
| `0x01` | 多舵机位置 | `[duration:2B][count:1B][id+pulse × N]` |
| `0x03` | 单舵机位置 | `[duration:2B][servo_id:1B][pulse:2B]` |
| `0x05` | 读取位置 | `[servo_id:1B]` |
| `0x07` | 设置偏移 | `[servo_id:1B][offset:1B]` |
| `0x09` | 读取偏移 | `[servo_id:1B]` |

### 总线舵机 (Func 5)

| 子命令 | 操作 | 载荷格式 |
|--------|------|----------|
| `0x01` | 设置位置 | `[duration:2B][count:1B][id+pos × N]` |
| `0x03` | 停止舵机 | `[count:1B][id × N]` |
| `0x05` | 读取位置 | `[servo_id:1B]` |
| `0x07` | 读取电压 | `[servo_id:1B]` |
| `0x09` | 读取温度 | `[servo_id:1B]` |
| `0x0B` | 卸载力矩 | `[servo_id:1B]` |
| `0x0C` | 加载力矩 | `[servo_id:1B]` |
| `0x10` | 写入 ID | `[servo_id:1B][new_id:1B]` |
| `0x20` | 设置偏差 | `[servo_id:1B][deviation:1B]` |
| `0x24` | 保存偏差 | `[servo_id:1B]` |
| `0x30` | 设置角度限制 | `[servo_id:1B][min:2B][max:2B]` |
| `0x34` | 设置电压限制 | `[servo_id:1B][min:2B][max:2B]` |
| `0x38` | 设置温度限制 | `[servo_id:1B][limit:1B]` |

### LED / 蜂鸣器 / RGB

| 功能 | Func ID | 载荷格式 |
|------|---------|----------|
| LED 闪烁 | 1 | `[led_id:1B][on:2B][off:2B][repeat:2B]` |
| 蜂鸣器 | 2 | `[freq:2B][on:2B][off:2B][repeat:2B]` |
| RGB 设色 | 11 | `[0x00][count:1B][idx:1B r g b × N]` |

### 电池 / OLED / 按键 / IMU

| 功能 | Func ID | 载荷格式 | 备注 |
|------|---------|----------|------|
| 电池报警 | 0 | `[0x01][limit:2B mV]` | — |
| 电池上报 | 0 | `[0x04][voltage:2B mV]` | 自动, 1000ms |
| OLED SSID | 10 | `[0x01][len:1B][string...]` | — |
| OLED IP | 10 | `[0x02][len:1B][string...]` | — |
| 按键事件 | 6 | `[key_id:1B][event:1B]` | 自动上报 |
| IMU 数据 | 7 | `[accel×3 + gyro×3: 24B float]` | 自动, 10ms |

---

## 10. 错误处理与调试

### 10.1 协议错误

| 错误类型 | 固件行为 |
|----------|----------|
| CRC 校验失败 | 帧被丢弃，无响应 |
| 无效 FUNC_ID | 帧被丢弃 |
| 舵机 ID 超范围 | 命令被忽略 |
| 数据长度为 0 | 正常处理（某些命令无参数） |

### 10.2 电机错误

- 类型超范围：默认使用 JGB520
- 速度值自动钳位：-1000.0 ~ +1000.0
- 编码器溢出：64 位计数器（实际不会溢出）

### 10.3 舵机错误

- 位置超过角度限制：钳位到限制值
- 电压超限：舵机可能自保护
- 温度超限：舵机可能关闭

### 10.4 调试技巧

1. 串口监视：使用串口工具 @ **1000000** baud
2. 响应帧格式与命令帧格式完全相同
3. 发送前务必验证 CRC8 校验和
4. 确保选择正确的电机类型后再调试速度控制
5. 舵机脉宽必须在 500-2500 μs 范围内，超范围无响应
6. IMU 开机后可能需要校准
7. 电池电压首次有效读数需等待约 1 秒

### 10.5 已知限制

- 最大数据载荷：256 字节/帧
- 最大总线舵机 ID：253
- 电机控制频率：20 Hz (50ms PID 周期)
- IMU 更新频率：100 Hz (10ms)
- 无速率限制：固件立即执行收到的命令

---

## 附录 A: FreeRTOS 任务调度

| 任务 | 周期 | 功能 |
|------|------|------|
| IMU 更新 | 10 ms | QMI8658 传感器数据读取 |
| 按键消抖 | 20 ms | GPIO 轮询 + 事件检测 |
| LED 闪烁 | 50 ms | 亮灭模式控制 |
| 蜂鸣器 | 50 ms | PWM 频率生成 |
| 电机 PID | 50 ms | 编码器读取 + 速度闭环 |
| 电池检测 | 100 ms | ADC 采样 + 电压上报 |

| 时间 (ms) | 0 | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|-----------|:-:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:---:|
| IMU | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 按键 | ✓ | | ✓ | | ✓ | | ✓ | | ✓ | | ✓ |
| LED/蜂鸣器 | ✓ | | | | | ✓ | | | | | ✓ |
| 电机 PID | ✓ | | | | | ✓ | | | | | ✓ |
| 电池 | ✓ | | | | | | | | | | ✓ |

## 附录 B: 硬件能力矩阵

| 功能 | 状态 | 说明 |
|------|------|------|
| 编码电机控制 | ✅ | 4 路，4 种电机类型，PID 闭环 |
| PWM 舵机 | ✅ | 4 路标准 50Hz 舵机 |
| 总线舵机 | ✅ | LX 协议，ID 寻址，18 条子命令 |
| IMU (6 轴) | ✅ | QMI8658，加速度 + 陀螺仪 |
| 电池监测 | ✅ | ADC 采样，低压报警 |
| RGB LED | ✅ | WS2812B，2 像素，24-bit |
| 状态 LED | ✅ | 2 路 GPIO LED，闪烁模式 |
| 蜂鸣器 | ✅ | 频率 + 时序控制 |
| 按键 | ✅ | 2 路 GPIO 输入，20ms 消抖 |
| OLED 显示 | ✅ | SSD1306 128×64，SSID/IP 显示 |
| USB 手柄 | ❌ | 代码存在但已禁用 (Lite) |
| 蓝牙 | ❌ | Lite 版本已移除 |
| LCD 显示 | ❌ | Lite 版本已移除 |
| LVGL GUI | ❌ | Lite 版本已移除 |
| SBUS 遥控 | ⚠️ | 代码存在，未充分测试 |

## 附录 C: I2C 设备地址

| 设备 | 地址 | 接口 | 用途 |
|------|------|------|------|
| QMI8658 | 0x6A | I2C_SOFT (PB8/PB9) | IMU 传感器 |
| SSD1306 | 0x3C | I2C1 (PB6/PB7) | OLED 显示屏 |

## 附录 D: 底盘运动学参数

| 底盘型号 | 类型 | 轮径 | 轴距 | 轮距 | 运动学模型 |
|----------|------|------|------|------|------------|
| JetAuto | 全向 | 96.5mm | 218mm | 195mm | Mecanum |
| JetTank | 差速 | 54.0mm | 203.8mm | — | Tank (差速) |
| TI4WD | 麦轮 | 45.0mm | 129mm | 145mm | Mecanum |
| TankBlack | 差速 | 54.0mm | 152.8mm | — | Tank (差速) |

## 附录 E: 通信方向汇总

| 方向 | 命令 |
|------|------|
| Host→Device（单向） | 电机速度、舵机位置、LED/蜂鸣器/RGB、电机类型切换、电池报警阈值 |
| Device→Host（自动上报） | 电池电压 (1000ms)、IMU 数据 (10ms)、按键事件 (触发时) |
| 双向（请求-响应） | 舵机位置读取、舵机电压/温度读取、舵机配置读写、PWM 偏移读写 |

> 所有命令立即执行，无握手确认机制（除显式请求-响应型命令外）。
