# 固件文档

STM32F407 硬件控制器固件相关文档。

> **说明**: 固件原名 "ROS Robot Controller Lite"，为第三方 STM32 控制板固件项目名称。
> AC_FS32 **不使用 ROS2**，仅通过串口协议与该控制板通信。

| 文档 | 说明 |
|------|------|
| [PROTOCOL_REFERENCE.md](PROTOCOL_REFERENCE.md) | 串口协议完整参考（帧格式、命令、传感器、外设） |
| [ARCHITECTURE_STM32.md](ARCHITECTURE_STM32.md) | STM32 固件系统架构与数据流 |

### 架构图

| 图表 | 说明 |
|------|------|
| [系统架构总览](diagrams/stm32_system_arch.svg) | MCU 内部层次：FreeRTOS → 任务 → 驱动 → 外设 |
| [协议状态机](diagrams/protocol_state_machine.svg) | 串口帧 6 状态解析流程 |
| [PID 控制环路](diagrams/pid_control_loop.svg) | 编码电机 PID 闭环控制 |
| [命令数据流](diagrams/command_data_flow.svg) | Host ↔ STM32 ↔ Hardware 三方交互 |

> 固件源码位于 `bak/RosRobotControllerLite_ros_250811/`
