# FIRMWARE SYSTEM ARCHITECTURE & DATA FLOW
## STM32F407 硬件串口协议控制器

> **注意**: 本文档描述 STM32F407 固件架构（原名 ROS Robot Controller Lite），非 AC_FS32 Python 应用架构。
> AC_FS32 不使用 ROS2，仅通过串口协议与该控制板通信。
> Python 应用架构请参考 [子模块开发手册](../SubmoduleDevelopment.md)。
> 串口协议详情请参考 [PROTOCOL_REFERENCE.md](PROTOCOL_REFERENCE.md)。

---

## SYSTEM BLOCK DIAGRAM

<p align="center">
  <img src="diagrams/stm32_system_arch.svg" alt="STM32 系统架构总览" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/stm32_system_arch.drawio)

---

## HARDWARE INTERFACE MAP

### STM32F407VET6 引脚与外设映射

| 外设 | 接口 | 引脚 | 说明 |
|------|------|------|------|
| **主串口** | UART1 (1Mbps) | PA9 (TX), PA10 (RX) | DMA 接收，与 Host 通信 |
| **编码电机 0** | TIM2 | PA0, PA1 | 正交编码器 AB 相 |
| **编码电机 1** | TIM3 | PA2, PA3 | 正交编码器 AB 相 |
| **编码电机 2** | TIM4 | PA6, PA7 | 正交编码器 AB 相 |
| **编码电机 3** | TIM4 | PD12, PD13 | 正交编码器 AB 相 |
| **电机 PWM** | TIM1 | PE8-PE11 | 4 路电机 PWM 输出 |
| **舵机 PWM** | TIM5 | PH12-PH15 | 4 路舵机 (50Hz, 500-2500μs) |
| **总线舵机** | UART3 | RX/TX | LX Bus 半双工协议 |
| **OLED** | I2C1 (硬件) | PB6, PB7 | SSD1306 @ 0x3C |
| **IMU** | I2C (软件) | PB8, PB9 | QMI8658 @ 0x6A (6 轴) |
| **RGB LED** | SPI1 | PA5-PA7 | WS2812B × 2 |
| **状态 LED** | GPIO | PE2, PE3, PE4 | LED1, LED2, LED3 |
| **按键** | GPIO | PE0, PE1 | Button0, Button1 (去抖) |
| **蜂鸣器** | GPIO/PWM | PC1 | 频率可调 |
| **电池检测** | ADC1 Ch10 | PC0 | 分压比 11:1 (100k+10k) |
| **看门狗** | IWDG | PC13 | 独立看门狗 |
| **USB (禁用)** | USB OTG | PA11, PA12 | Lite 版已移除手柄支持 |

---

## SERIAL PROTOCOL STATE MACHINE

<p align="center">
  <img src="diagrams/protocol_state_machine.svg" alt="串口帧解析状态机" width="80%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/protocol_state_machine.drawio)

---

## COMMAND FLOW & SENSOR DATA FLOW

<p align="center">
  <img src="diagrams/command_data_flow.svg" alt="命令与传感器数据流" width="100%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/command_data_flow.drawio)

### 电池电压计算公式

```
ADC 采样: 7.4V → 分压(11:1) → 0.67V → ADC 12-bit ≈ 2744 counts
电压计算: volt = 1210 / adc_ref × adc_value × 11 ≈ 7400 mV
低通滤波: battery_volt = battery_volt × 0.95 + volt × 0.05
低压报警: < 6300mV 持续 10s → buzzer_didi(2100Hz, 800ms/200ms, ×5)
```

---

## TIMER TASK SCHEDULING

> FreeRTOS Tick Rate: 1000 Hz (1ms ticks)

| 定时器 | 周期 | 回调函数 | 功能 |
|--------|------|---------|------|
| LED | 50ms | `led_timer_callback()` | 2 路 LED 闪烁模式 |
| Buzzer | 50ms | `buzzer_timer_callback()` | 频率脉冲生成 |
| Button | 20ms | `button_timer_callback()` | 去抖 + 按键事件上报 |
| Battery | 100ms | `battery_check_timer_callback()` | ADC 采样 → 电压计算 → 低压报警 (每 1s 上报) |
| Motor PID | 50ms | `encoder_motor_control()` | PID 速度闭环 → PWM 更新 (在 App Task 中) |
| IMU | 10ms | `read_sensor_data()` | QMI8658 I2C 轮询 (独立任务) |

---

## MOTOR CONTROL LOOP (PID)

<p align="center">
  <img src="diagrams/pid_control_loop.svg" alt="PID 电机闭环控制" width="90%"/>
</p>

> [📐 在 draw.io 中编辑](diagrams/pid_control_loop.drawio)

---

## INTERRUPT PRIORITY HIERARCHY

| 优先级 | 中断源 | 说明 |
|--------|--------|------|
| **0 (最高)** | UART1 RX (DMA) | 串口协议接收 |
| **0** | SysTick | FreeRTOS 任务调度 |
| **1** | TIM Encoders | 编码器计数 |
| **1** | ADC DMA | 电池电压采样 |
| **2** | I2C | IMU 通信 |
| **3** | GPIO External | 按键中断 |
| **15 (最低)** | — | 未使用 |

---

## MEMORY MAP (Approximate)

| 地址范围 | 区域 | 大小 | 内容 |
|----------|------|------|------|
| `0x08000000` | **Flash** | 512 KB | 固件代码 |
| | | ~100 KB | HAL 驱动 |
| | | ~50 KB | FreeRTOS 内核 |
| | | ~150 KB | 应用代码 |
| | | ~150 KB | 库代码 |
| `0x08080000` | Flash 末尾 | — | — |
| `0x20000000` | **SRAM** | 192 KB | 运行时数据 |
| | | 8 KB | 栈 (向下增长) |
| | | 100 KB | FreeRTOS 堆 |
| | | 50 KB | 全局变量 |
| | | 1 KB | UART RX 环形缓冲 |
| | | 8 KB | DMA 缓冲 |
| | | 2 KB | 电机对象 |
| | | 2 KB | 舵机对象 |
| | | 1 KB | 帧解析缓冲 |
| `0x20030000` | SRAM 末尾 | — | — |

---

## COMMUNICATION SUMMARY

**Unidirectional (Host → Device):**
- Motor speed commands
- Servo position commands
- LED/buzzer control
- RGB LED colors
- Motor type switching
- Battery alarm threshold

**Unidirectional (Device → Host, Autonomous):**
- Battery voltage (every 1000ms)
- IMU sensor data (every 10ms if enabled)
- Button/key events (when pressed)

**Bidirectional (Request-Response):**
- Servo position read
- Servo voltage/temp read
- Servo configuration read/write
- PWM servo offset read/write

**No Handshaking:**
- All commands executed immediately
- No acknowledgment unless explicitly responded
\\\

---

## PERFORMANCE METRICS

| Metric | Value | Notes |
|--------|-------|-------|
| Protocol Baud Rate | 1000000 bps | 125 KB/s theoretical max |
| Frame Min Time | ~0.5 ms | Header+checksum |
| Frame Max Time | ~25 ms | 256 bytes + overhead |
| Motor Control Latency | <100 ms | From RX to PWM update |
| IMU Update Rate | 100 Hz (10 ms) | QMI8658 capable |
| Battery Update Rate | 10 Hz (100 ms) | ADC + filtering |
| Button Debounce | 20 ms | ISR polling period |
| CPU Load | ~30% | FreeRTOS + drivers |
| RAM Usage | ~120 KB | Of 192 KB available |
| Flash Usage | ~300 KB | Of 512 KB available |

---

## 固件源码目录结构

> 源码位于 `bak/RosRobotControllerLite_ros_250811/`

### Hiwonder/ — 主固件代码

| 子目录 | 关键文件 | 职责 |
|--------|----------|------|
| Peripherals/ | encoder_motor, pwm_servo, serial_servo, QMI8658, led, buzzer, button, rgb_spi | 硬件外设驱动 |
| Chassis/ | chassis, differential_chassis, mecanum_chassis | 底盘运动学 |
| Misc/ | packet (核心协议), checksum (CRC8), pid, sbus | 工具函数 |
| System/ | app (主入口), packet_handle (命令分发), battery_handle, oled_handle, global | 应用逻辑 |
| Portings/ | packet_porting, motor_porting, pwm_servo_porting, motors_param, serial_servo | HAL 适配 |

### Core/ — STM32 HAL & RTOS

- `Core/Inc/` — HAL 头文件 (main.h, gpio.h, usart.h, tim.h, FreeRTOSConfig.h)
- `Core/Src/` — HAL 源文件 + FreeRTOS 内核、中断处理

### Middlewares/ — 第三方库

- FreeRTOS — 实时操作系统内核
- lwrb — 轻量级环形缓冲区
- lwmem — 轻量级内存分配器
- u8g2 — OLED 图形库

### 构建配置 (global_conf.h)

```c
#define ENABLE_OLED              1  // OLED 显示
#define ENABLE_IMU               1  // IMU 传感器
#define ENABLE_BATTERY_LOW_ALARM 1  // 低压报警
#define ENABLE_LVGL              0  // LVGL GUI（Lite 禁用）
```

