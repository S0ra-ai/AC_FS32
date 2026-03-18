# FIRMWARE SYSTEM ARCHITECTURE & DATA FLOW
## STM32F407 硬件串口协议控制器

> **注意**: 本文档描述 STM32F407 固件架构（原名 ROS Robot Controller Lite），非 AC_FS32 Python 应用架构。
> AC_FS32 不使用 ROS2，仅通过串口协议与该控制板通信。
> Python 应用架构请参考 [子模块开发手册](../SubmoduleDevelopment.md)。
> 串口协议详情请参考 [PROTOCOL_REFERENCE.md](PROTOCOL_REFERENCE.md)。

---

## SYSTEM BLOCK DIAGRAM

\\\
┌─────────────────────────────────────────────────────────────────┐
│                    STM32F407 Microcontroller                     │
│                         (168 MHz)                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                   FreeRTOS Kernel                        │   │
│  │  (Task Scheduler, Timers, Message Queues, Mutexes)      │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│    ┌─────────────────────────┼──────────────────────────────┐   │
│    ▼                         ▼                              ▼   │
│  ┌──────────────┐   ┌────────────────┐   ┌───────────────┐     │
│  │  App Task    │   │ Periodic Tasks │   │ ISR Handlers  │     │
│  │  (main app)  │   │ (timers)       │   │ (UART,DMA...)│     │
│  └──────────────┘   └────────────────┘   └───────────────┘     │
│         │                   │                      │             │
└─────────┼───────────────────┼──────────────────────┼─────────────┘
          │                   │                      │
          ▼                   ▼                      ▼
    ┌──────────────┐   ┌──────────────┐   ┌─────────────────┐
    │ Driver Layer │   │ Sensor Read  │   │ Protocol Recv   │
    │ (GPIO/PWM/   │   │ (IMU, ADC)   │   │ (UART RX ISR)   │
    │  Timer/I2C)  │   └──────────────┘   └─────────────────┘
    └──────────────┘           │                    │
         │                      │                    │
         ▼                      ▼                    ▼
    ┌──────────────┐   ┌──────────────┐   ┌─────────────────┐
    │ Peripheral   │   │   Global     │   │  Packet Parser  │
    │ Objects      │   │   Variables  │   │  (State Machine)│
    │ (motor, servo)   │               │   │                 │
    └──────────────┘   └──────────────┘   └─────────────────┘
                             │                    │
                             └────────┬───────────┘
                                      ▼
                        ┌─────────────────────────┐
                        │  Command Dispatcher     │
                        │  (packet_handle.c)      │
                        │  Callback handlers:     │
                        │  - motor_handle()       │
                        │  - servo_handle()       │
                        │  - led_handle()         │
                        │  - buzzer_handle()      │
                        │  - battery_handle()     │
                        │  - rgb_handle()         │
                        │  - oled_handle()        │
                        └─────────────────────────┘
                             │
                ┌────────────┼────────────┐
                ▼            ▼            ▼
            ┌────────┐  ┌────────┐  ┌────────┐
            │ Motors │  │ Servos │  │ Other  │
            │        │  │        │  │ Devices│
            └────────┘  └────────┘  └────────┘
\\\

---

## HARDWARE INTERFACE MAP

\\\
┌──────────────────────────────────────────────────────────┐
│              STM32F407VET6 Pinout & Interfaces           │
├──────────────────────────────────────────────────────────┤
│                                                          │
│  UART1 (1000000 baud)                                  │
│  ├─ PA9  (TX) ────────────────────────┐                │
│  └─ PA10 (RX) ────────────────────────┼──► to Host    │
│              (with DMA for RX)        │   (USB/BT)    │
│                                       └────────────────┤
│                                                        │
│  MOTOR ENCODERS (4x motors)                           │
│  ├─ Motor 0: PA0/PA1 (encoder AB)   ┐                │
│  ├─ Motor 1: PA2/PA3 (encoder AB)   │                │
│  ├─ Motor 2: PA6/PA7 (encoder AB)   ├──► TIM2/3/4  │
│  └─ Motor 3: PD12/PD13 (encoder AB) ┘                │
│                                                        │
│  PWM CONTROL (4x motors + 4x servos)                   │
│  ├─ Motor PWM: PE8-PE11  ──────────────► TIM1        │
│  └─ Servo PWM: PH12-PH15 ──────────────► TIM5        │
│                                                        │
│  SERIAL SERVO (LX Bus Protocol)                        │
│  ├─ UART3 (RX/TX) ─────────────────────────────────┐  │
│  └─ (half-duplex control)                          │  │
│                                                    │  │
│  I2C (TWO INSTANCES)                              │  │
│  ├─ I2C1: PB6/PB7                                │  │
│  │  └─ OLED SSD1306 @ 0x3C                      │  │
│  │                                                │  │
│  └─ I2C_SOFT (Bit-Banged): PB8/PB9              │  │
│     └─ IMU QMI8658 @ 0x6A (6-axis)              │  │
│                                                    │  │
│  SPI1 (RGB LED Control)                           │  │
│  ├─ PA5  (CLK)   ──────────────────┐              │  │
│  ├─ PA6  (MOSI)  ──────────────────┼──► WS2812B  │  │
│  └─ PA7  (MISO)  ──────────────────┘   (2 pixels)│  │
│                                                    │  │
│  GPIO (Digital I/O)                               │  │
│  ├─ PE2, PE3  : LED1, LED2 (status)             │  │
│  ├─ PE4       : LED3                             │  │
│  ├─ PE0, PE1  : Button0, Button1 (GPIO + debounce)   │
│  ├─ PC1       : Buzzer (PWM frequency)          │  │
│  └─ PC13      : Watchdog (IWDG)                 │  │
│                                                    │  │
│  ADC1 (Analog to Digital)                        │  │
│  ├─ PC0  : Battery voltage (VIN)                │  │
│  │         Divider: 100k + 10k → 11x attenuation    │
│  └─ (DMA to mem for polling)                    │  │
│                                                    │  │
│  USB Host Support (DISABLED in Lite)             │  │
│  ├─ PA11/PA12 : USB_DM/USB_DP                  │  │
│  └─ (Gamepad support removed)                   │  │
│                                                    │  │
└────────────────────────────────────────────────────────┘
\\\

---

## SERIAL PROTOCOL STATE MACHINE

\\\
                    ┌─────────────────┐
                    │                 │
                    │   IDLE STATE    │
                    │ (looking for AA) │
                    │                 │
                    └────────┬────────┘
                             │
                    Byte = 0xAA?
                             │ Yes
                             ▼
                    ┌─────────────────┐
                    │ STARTBYTE1_FOUND│
                    │ (looking for 55) │
                    └────────┬────────┘
                             │
                    Byte = 0x55?
                             │ Yes
                             ▼
                    ┌─────────────────┐
                    │ STARTBYTE2_FOUND│
                    │ (read function) │
                    └────────┬────────┘
                             │
                    Func < PACKET_FUNC_NONE?
                             │ Yes
                             ▼
                    ┌─────────────────┐
                    │ FUNC_READ       │
                    │ (read length)   │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │ LENGTH_READ     │
                    │ (read data)     │
                    └────────┬────────┘
                             │
                    data_index >= data_length?
                             │ Yes
                             ▼
                    ┌─────────────────┐
                    │ CHECKSUM_READ   │
                    │ (verify CRC8)   │
                    └────────┬────────┘
                             │
                    CRC OK?  │ Yes     CRC Failed?
                             │         │
                             ▼         ▼
                         ┌───────┐  ┌──────────┐
                         │ CALL  │  │ DISCARD  │
                         │HANDLER│  │ FRAME    │
                         └───────┘  └──────────┘
                             │           │
                             └─────┬─────┘
                                   │
                                   ▼
                    ┌─────────────────────────┐
                    │ RESET TO IDLE_STATE     │
                    │ (ready for next frame)  │
                    └─────────────────────────┘
\\\

---

## COMMAND FLOW EXAMPLE: Set Motor Speed

\\\
HOST                           STM32F407                  HARDWARE
 │                                │                          │
 │  [AA 55 03 05 00 00...]       │                          │
 │─────────────────────────────►│ UART1 ISR                │
 │                              ├─ DMA to rx_fifo          │
 │                              ├─ packet_recv()           │
 │                              │  (state machine parse)    │
 │                              ├─ CRC8 verify             │
 │                              ├─ Call packet_motor_handle│
 │                              │   ├─ Cast to MotorSingalCtrlCommand
 │                              │   ├─ Extract motor_id    │
 │                              │   ├─ Extract speed(float)│
 │                              │   └─ motors[id]->pid_controller.set_point = speed
 │                              │                          │
 │                              │ Motor Control Task       │
 │                              │ (50ms timer)             │
 │                              │  └─ encoder_motor_control()
 │                              │     ├─ Read encoder count
 │                              │     ├─ Calculate rps     │
 │                              │     ├─ PID update       │
 │                              │     └─ pwm_set_pulse()  ├──────────────────┐
 │                              │                          │  PWM (TIM1)      │
 │                              │                          │  PE8-PE11        │
 │                              │                          │  Updates motor   │
 │                              │                          │                  │
 │                              │                          ├──► Motor rotates │
 │                              │                          │    at set speed  │
 │                              │                          │                  │
 │◄─────────────── No response sent ──────────────────────┤  (no feedback)   │
 │                              │                          │                  │
 └──────────────────────────────┴──────────────────────────┴──────────────────┘
\\\

---

## SENSOR DATA FLOW EXAMPLE: Read IMU

\\\
STM32F407                      QMI8658 (I2C)
 │                                 │
 │ IMU Update Task (10ms)          │
 │  └─ read_sensor_data()          │
 │     ├─ I2C_ReadReg(0x35-0x3A)  ├─ Acceleration registers
 │     │   (soft I2C bitbang)      │
 │     │   (accel X/Y/Z)           │
 │     │                            │
 │     ├─ I2C_ReadReg(0x3B-0x3F)  ├─ Gyro registers
 │     │   (gyro X/Y/Z)            │
 │     │                            │
 │     └─ Convert raw to float     │
 │        (sensor calibration)     │
 │                                  │
 │ packet_transmit() [triggered manually or periodically]
 │  ├─ packet_serialize()
 │  │  ├─ Pack: [0xAA][0x55][0x07]...
 │  │  ├─ Data: accel[3] + gyro[3] (24 bytes)
 │  │  ├─ CRC8 checksum
 │  │  └─ Send via UART1 TX DMA
 │  │
 │  └─ UART1 TX ISR (triggered when done)
 │     └─ Buffer ready for next transmission
 │
 │ HOST receives:
 │  [AA 55 07 18 accel_x accel_y accel_z gyro_x gyro_y gyro_z CRC8]
 │         ▲  ▲
 │     FUNC_IMU  24 bytes
\\\

---

## BATTERY MONITORING FLOW

\\\
Battery (7.4V nominal)
 │
 ▼
Voltage Divider (100k + 10k)
 │
 ├─ Actual: 7.4V → ADC: 7.4/11 ≈ 0.67V
 │
 ▼
ADC1 Channel 10 (PC0) - 12-bit (0-4095 counts)
 │
 ├─ 0.67V → ~2744 counts
 │
 ▼
battery_check_timer_callback() (100ms)
 │
 ├─ Read ADC: adc_value[1] = 2744
 ├─ Read Vref: adc_value[0] = known
 │
 ├─ Voltage calc:
 │   volt = 1210 / adc_value[0] * adc_value[1] * 11
 │        = 1210 / ref_count * 2744 * 11
 │        ≈ 7400 mV (7.4V)
 │
 ├─ Low-pass filter:
 │   battery_volt = battery_volt * 0.95 + volt * 0.05
 │
 ├─ Report every 1000ms:
 │   packet_transmit(PACKET_FUNC_SYS, [0x04, voltage_uint16])
 │
 └─ Check alarm (every 100ms):
    If battery_volt < 6300mV for > 10 seconds:
      buzzer_didi(freq=2100, on=800ms, off=200ms, repeat=5)
\\\

---

## TIMER TASK SCHEDULING

\\\
FreeRTOS Tick Rate: 1000 Hz (1ms ticks)

Timer Callbacks (via osTimerCallback):

LED Timer (50ms):
  └─ led_timer_callback()
     └─ Update 2x LED flashing patterns

Buzzer Timer (50ms):
  └─ buzzer_timer_callback()
     └─ Generate frequency pulses

Button Timer (20ms):
  └─ button_timer_callback()
     └─ Debounce & event detection
     └─ Report key presses to host

Battery Check (100ms):
  └─ battery_check_timer_callback()
     └─ Read ADC
     └─ Calc voltage
     └─ Report every 1000ms
     └─ Check low-voltage alarm

Motor Control (50ms - in app_task loop):
  └─ encoder_motor_control()
     └─ PID speed loop update
     └─ Update PWM duty cycle

IMU Update (10ms - in dedicated task):
  └─ read_sensor_data()
     └─ Poll QMI8658 via I2C
     └─ Report to host (optional)
\\\

---

## MOTOR CONTROL LOOP (PID)

\\\
         Speed Setpoint (float, -1000 to +1000)
         │
         ▼
    ┌─────────────┐
    │ Encoder     │  Read 16/32-bit counter
    │ Read        │  Calculate Δcounts over Δtime
    └─────────────┘
         │
         ▼
    ┌─────────────┐
    │ RPS Calc    │  RPS = Δcounts / (ticks_per_circle × Δtime)
    └─────────────┘
         │
         ▼
    ┌─────────────┐   Error = setpoint - actual_rps
    │ PID         │   P = Kp × error
    │ Controller  │   I += Ki × error × dt
    └─────────────┘   D = Kd × (error_rate)
         │            Output = P + I + D
         ▼
    ┌─────────────┐
    │ PWM Output  │  Clamp to -1000..+1000
    │ Limiter     │  (or motor max RPS limit)
    └─────────────┘
         │
         ▼
    ┌─────────────┐
    │ H-Bridge    │  PWM duty cycle
    │ Control     │  Direction + Speed
    └─────────────┘
         │
         ▼
    Motor Rotation
\\\

---

## INTERRUPT PRIORITY HIERARCHY

\\\
Priority 0 (Highest):
  └─ UART1 RX (DMA) - Protocol reception
  └─ SysTick (FreeRTOS) - Task scheduling

Priority 1:
  └─ TIM Encoders - Encoder counting
  └─ ADC DMA - Battery voltage read

Priority 2:
  └─ I2C - IMU communication

Priority 3:
  └─ GPIO External - Button interrupts

Priority 15 (Lowest):
  └─ Unused
\\\

---

## MEMORY MAP (Approximate)

\\\
0x08000000 ├─ Firmware Code
           │  ├─ HAL drivers (100 KB)
           │  ├─ FreeRTOS kernel (50 KB)
           │  ├─ Application code (150 KB)
           │  └─ Library code (150 KB)
           │
0x08080000 ├─ (End of Flash: 512 KB STM32F407VET6)
           │
0x20000000 ├─ SRAM
           │  ├─ Stack (8 KB, grows down)
           │  ├─ FreeRTOS heap (100 KB)
           │  ├─ Global variables (50 KB)
           │  ├─ UART RX ring buffer (1 KB)
           │  ├─ DMA buffers (8 KB)
           │  ├─ Motor objects (2 KB)
           │  ├─ Servo objects (2 KB)
           │  └─ Packet buffer (1 KB)
           │
0x20030000 └─ (End of SRAM: 192 KB)
\\\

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

