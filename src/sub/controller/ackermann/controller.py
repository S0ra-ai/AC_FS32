
#!/usr/bin/env python3
# coding=utf-8

'''
:brief 阿克曼底盘控制器
:desc 实现阿克曼转向底盘的控制逻辑，集成sdk.py硬件控制功能

:author yy
<<<<<<< HEAD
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
=======
:date 2026/01/05
:version 0.1.0
>>>>>>> develop
'''

import logging
<<<<<<< HEAD
=======
from typing import Dict, Any, Optional
from ..base import BaseChassisController
>>>>>>> develop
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
<<<<<<< HEAD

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
=======
        self.current_linear_speed = 0.0
        self.current_angular_speed = 0.0
        self.steering_angle = 0.0
    
    def initialize(self) -> bool:
        '''
        :brief 初始化底盘控制器
        :return 初始化是否成功
        '''
        try:
            # TODO: 在此处添加实际硬件初始化代码
            # 例如: 连接串口、初始化电机驱动、舵机控制器等
            
            self._initialized = True
            logger.info("阿克曼底盘控制器初始化成功")
            return True
            
        except Exception as e:
            logger.error(f"阿克曼底盘控制器初始化失败: {e}")
            return False
    
    def move(self, linear_speed: float, angular_speed: float) -> bool:
        '''
        :brief 控制底盘移动
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return 命令是否成功执行
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # 验证并限制速度
            linear_speed, angular_speed = self.validate_speed(linear_speed, angular_speed)
            
            # 计算转向角和轮速
            steering_angle = self.kinematics.calculate_steering_angle(
                linear_speed, angular_speed
            )
            
            # 如果无法计算转向角，使用0度（直行）
            if steering_angle is None:
                steering_angle = 0.0
            
>>>>>>> develop
            wheel_speeds = self.kinematics.calculate_wheel_speeds(
                linear_speed, steering_angle
            )
<<<<<<< HEAD
        except Exception as e:
            self._report_error("NO_RESPONSE", "轮速计算失败", e)
=======
            
            # 如果无法计算轮速，使用默认值
            if wheel_speeds is None:
                left_speed, right_speed = linear_speed, linear_speed
            else:
                left_speed, right_speed = wheel_speeds
            
            # TODO: 在此处添加实际的硬件控制代码
            # 例如: 设置舵机角度、控制电机速度等
            # self.servo.set_angle(steering_angle)
            # self.motor_left.set_speed(left_speed)
            # self.motor_right.set_speed(right_speed)
            
            # 更新当前状态
            self.current_linear_speed = linear_speed
            self.current_angular_speed = angular_speed
            self.steering_angle = steering_angle
            
            logger.debug(f"移动: 线速度={linear_speed:.2f}, 角速度={angular_speed:.2f}, "
                        f"转向角={self.steering_angle:.2f}°")
            return True
            
        except Exception as e:
            logger.error(f"移动命令失败: {e}")
>>>>>>> develop
            return False

        # ---------- 下发命令 ----------
        try:
<<<<<<< HEAD
            self.board.pwm_servo_set_position(
                0.2,
                [[self.config.steering_servo_id, servo_pulse]],
            )

            motor_cmd = [[mid, self.kinematics.speed_mps_to_rps(v)]
                         for mid, v in wheel_speeds.items()]

            self.board.set_motor_speed(motor_cmd)

        except Exception as e:
            self._report_error("COMMUNICATION_FAIL", "串口通信失败", e)
=======
            # TODO: 在此处添加停止硬件的代码
            # 例如: 停止电机、舵机回中等
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.info("底盘已停止")
            return True
            
        except Exception as e:
            logger.error(f"停止命令失败: {e}")
>>>>>>> develop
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
<<<<<<< HEAD

        logger.info("=== 运动中实时监测 ===")
        self.monitor.monitor_during_motion(duration=duration, interval=interval)

        logger.info("=== 运动后状态读取 ===")
        self.stop()
        self.monitor.read_once()

        return True

=======
        
        try:
            # TODO: 紧急停止硬件
            # 例如: 立即切断电机电源
            
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.warning("紧急停止！")
            return True
            
        except Exception as e:
            logger.error(f"紧急停止失败: {e}")
            return False
    
    def resume(self) -> bool:
        '''
        :brief 从紧急停止状态恢复
        :return 恢复是否成功
        '''
        if not self._initialized:
            logger.error("控制器未初始化")
            return False
        
        try:
            # TODO: 恢复硬件到正常状态
            
            logger.info("底盘已恢复")
            return True
            
        except Exception as e:
            logger.error(f"恢复失败: {e}")
            return False
    
    def get_chassis_status(self) -> Optional[Dict[str, Any]]:
        '''
        :brief 获取底盘状态
        :return 状态字典
        '''
        if not self._initialized:
            return None
        
        return {
            'initialized': self._initialized,
            'linear_speed': self.current_linear_speed,
            'angular_speed': self.current_angular_speed,
            'steering_angle': self.steering_angle,
            'chassis_type': 'ackermann'
        }
    
    def shutdown(self) -> bool:
        '''
        :brief 关闭底盘控制器
        :return 关闭是否成功
        '''
        try:
            # TODO: 关闭硬件连接
            # 例如: 关闭串口、释放资源等
            
            self._initialized = False
            self.current_linear_speed = 0.0
            self.current_angular_speed = 0.0
            self.steering_angle = 0.0
            
            logger.info("阿克曼底盘控制器已关闭")
            return True
            
        except Exception as e:
            logger.error(f"关闭失败: {e}")
            return False
    
    def get_communication_status(self) -> Dict[str, Any]:
        '''
        :brief 获取通信状态
        :return 通信状态字典
        '''
        if not self._initialized:
            return {
                'connected': False,
                'error': '控制器未初始化'
            }
        
        # TODO: 在此处添加实际的通信状态检查
        # 例如: 检查串口连接状态
        
        return {
            'connected': self._initialized,
            'chassis_type': 'ackermann'
        }
>>>>>>> develop
