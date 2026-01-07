
#!/usr/bin/env python3
# coding=utf-8

'''
:brief 阿克曼底盘控制器
:desc 实现阿克曼转向底盘的控制逻辑，集成sdk.py硬件控制功能

:author yy
:date 2026/01/07
:version 0.3.0
:history
    0.3.0 - 2026/01/07
        :brief 优化硬件控制实现
        :details 使用所有四个电机（前后轮）控制，集成配置化电机ID管理，
                优化舵机控制参数，使用默认串口配置
    0.2.0 - 2026/01/06
        :brief 添加硬件控制实现，集成sdk.py功能
        :details 实现了初始化、移动、停止、紧急停止、恢复等硬件控制功能
    0.1.0 - 2026/01/05
        :brief First Commit
'''

import logging
from .config import AckermannConfig
from .kinematics import AckermannKinematics
from .status_monitor import ChassisStatusMonitor
from ..sdk import Board   

logger = logging.getLogger(__name__)

# ---------------- 错误类别约定 ----------------
FATAL_ERRORS = (
    "NO_RESPONSE",
    "OUT_OF_RANGE",
    "INVALID_VALUE",
    "COMMUNICATION_FAIL",
)

NORMAL_ERRORS = (
    "READ_VOLTAGE_FAIL",
    "READ_TEMPERATURE_FAIL",
    "READ_CURRENT_FAIL",
)


class AckermannChassisController:
    """  
    阿克曼底盘控制器
    """

    def __init__(self, config: AckermannConfig):
        self.config = config
        self.kinematics = AckermannKinematics(config)

        # -------- 串 口板连接 --------
        self.board = Board(device="/dev/rrc", baudrate=1000000, timeout=1)
        self.board.enable_reception(True)

        # -------- 状态监测器 --------
        self.monitor = ChassisStatusMonitor(self.board, controller_ref=self)

    # ===============================================================
    #                 统一错误处理函数
    # ===============================================================

    def _report_error(self, err_type: str, message: str, exc: Exception | None = None):
        """
        :brief 控制器错误统一处理
        """

        is_fatal = err_type in FATAL_ERRORS

        if is_fatal:
            logger.error(f"[FATAL] {err_type} - {message}")
        else:
            logger.warning(f"[ERROR] {err_type} - {message}")

        if exc:
            logger.exception(exc)

        # -------- 框架方法适配 --------
        try:
            self.handle_error(Exception(message), fatal=is_fatal)
        except Exception:
            pass

        # -------- 致命错误安全停车 --------
        if is_fatal:
            try:
                self.stop()
            except Exception:
                pass

    # ===============================================================
    #                       控制方法
    # ===============================================================

    def stop(self):
        """停车"""
        self.board.set_motor_speed([
            [self.config.left_front_motor_id,  0.0],
            [self.config.right_front_motor_id, 0.0],
            [self.config.left_rear_motor_id,   0.0],
            [self.config.right_rear_motor_id,  0.0],
        ])

        self.board.pwm_servo_set_position(
            0.2,
            [[self.config.steering_servo_id, self.config.servo_neutral]]
        )

        logger.info("车辆已停止")

    def drive(self, linear_speed: float, angular_speed: float) -> bool:
        """
        :brief 单次运动指令（含致命错误判断）
        """

        if linear_speed is None or angular_speed is None:
            self._report_error("INVALID_VALUE", "输入速度为空")
            return False

        # ---------- 计算 steering angle ----------
        try:
            steering_angle = self.kinematics.calculate_steering_angle(
                linear_speed, angular_speed
            )
        except Exception as e:
            self._report_error("NO_RESPONSE", "无法计算转向角", e)
            return False

        if steering_angle is None:
            self._report_error("NO_RESPONSE", "运动学未返回转向角")
            return False

        if abs(steering_angle) > self.config.max_steering_angle:
            self._report_error(
                "OUT_OF_RANGE",
                f"转向角超限: {steering_angle} > {self.config.max_steering_angle}",
            )
            return False

        # ---------- 舵机 PWM ----------
        try:
            servo_pulse = self.kinematics.calculate_servo_pulse(steering_angle)
        except Exception as e:
            self._report_error("NO_RESPONSE", "舵机脉宽计算失败", e)
            return False

        # ---------- 轮速 ----------
        try:
            wheel_speeds = self.kinematics.calculate_wheel_speeds(
                linear_speed, angular_speed
            )
        except Exception as e:
            self._report_error("NO_RESPONSE", "轮速计算失败", e)
            return False

        # ---------- 下发命令 ----------
        try:
            self.board.pwm_servo_set_position(
                0.2,
                [[self.config.steering_servo_id, servo_pulse]],
            )

            motor_cmd = [[mid, self.kinematics.speed_mps_to_rps(v)]
                         for mid, v in wheel_speeds.items()]

            self.board.set_motor_speed(motor_cmd)

        except Exception as e:
            self._report_error("COMMUNICATION_FAIL", "串口通信失败", e)
            return False

        logger.info(f"执行运动: v={linear_speed:.2f}, w={angular_speed:.2f}")
        return True

    # ===============================================================
    #                   集成“实时监测”的运动接口
    # ===============================================================

    def drive_with_monitor(self, linear_speed: float, angular_speed: float,
                           duration: float, interval: float = 0.3):
        """
        :brief 前-中-后三阶段状态监测
        """

        logger.info("=== 运动前状态读取 ===")
        self.monitor.read_once()

        ok = self.drive(linear_speed, angular_speed)
        if not ok:
            return False

        logger.info("=== 运动中实时监测 ===")
        self.monitor.monitor_during_motion(duration=duration, interval=interval)

        logger.info("=== 运动后状态读取 ===")
        self.stop()
        self.monitor.read_once()

        return True

