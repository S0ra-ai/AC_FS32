#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
机器人综合控制器 - 整合阿克曼底盘和舵机控制
Integrated Robot Controller - Combines Ackermann Chassis and Servo Control

功能特性 (Features):
1. 阿克曼底盘运动控制 (Ackermann chassis motion control)
2. PWM舵机控制 (PWM servo control)
3. 总线舵机控制 (Bus servo control)
4. 传感器数据读取 (Sensor data reading)
5. 无需ROS2环境 (No ROS2 required)
6. 增强错误检测和处理 (Enhanced error detection and handling)

:author yy
:date 2026/1/5
:version 0.1.0
:history
    0.1.0 - 2026/1/5
        :brief First Commit
"""


import sys
import time
import math
import threading
import queue
import struct
import serial
import logging
from enum import Enum, IntEnum
from collections import deque
import os
import logging

# 导入SDK
from ros_robot_controller_sdk import Board


# ============================================
# 配置日志系统
# ============================================

# 配置根日志记录器
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('robot_controller.log')
    ]
)

# 创建模块日志记录器
logger = logging.getLogger(__name__)


# ============================================
# 自定义异常类
# ============================================

class RobotError(Exception):
    """机器人控制器基础异常"""
    pass

class ConnectionError(RobotError):
    """连接异常"""
    pass

class CommunicationError(RobotError):
    """通信异常"""
    pass

class InvalidParameterError(RobotError):
    """参数异常"""
    pass

class TimeoutError(RobotError):
    """超时异常"""
    pass

class HardwareError(RobotError):
    """硬件异常"""
    pass

class FatalError(RobotError):
    """致命错误"""
    pass


# ============================================
# 错误处理器
# ============================================

class ErrorHandler:
    """错误处理器"""
    
    @staticmethod
    def handle_error(error, fatal=False, module_name="", operation=""):
        """处理错误
        
        Args:
            error: 异常对象
            fatal: 是否为致命错误
            module_name: 模块名称
            operation: 操作名称
        """
        error_type = "致命错误" if fatal else "普通错误"
        module_prefix = f"[{module_name}] " if module_name else ""
        operation_prefix = f"操作[{operation}]: " if operation else ""
        
        if fatal:
            # 致命错误：记录错误并抛出
            logger.error(f"{module_prefix}{operation_prefix}{error_type}: {error}")
            if isinstance(error, FatalError):
                raise error
            else:
                raise FatalError(f"{operation_prefix}{error}") from error
        else:
            # 普通错误：记录错误但不抛出
            logger.warning(f"{module_prefix}{operation_prefix}{error_type}: {error}")
            return None
    
    @staticmethod
    def validate_response(response, operation_name=""):
        """验证响应
        
        Args:
            response: 响应数据
            operation_name: 操作名称
            
        Returns:
            bool: 响应是否有效
            
        Raises:
            FatalError: 如果响应无效（致命错误）
        """
        if response is None:
            raise FatalError(f"{operation_name}: 无响应")
        
        # 如果是列表或元组，检查是否为空
        if isinstance(response, (list, tuple)) and len(response) == 0:
            raise FatalError(f"{operation_name}: 返回空结果")
        
        return True
    
    @staticmethod
    def validate_range(value, min_val, max_val, value_name=""):
        """验证数值范围
        
        Args:
            value: 数值
            min_val: 最小值
            max_val: 最大值
            value_name: 数值名称
            
        Returns:
            bool: 是否在范围内
            
        Raises:
            FatalError: 如果超出范围（致命错误）
        """
        if value < min_val or value > max_val:
            raise FatalError(f"{value_name}超出范围: {value} (应在{min_val}-{max_val}之间)")
        return True
    
    @staticmethod
    def validate_type(value, expected_type, value_name=""):
        """验证数据类型
        
        Args:
            value: 值
            expected_type: 期望类型
            value_name: 值名称
            
        Returns:
            bool: 类型是否正确
            
        Raises:
            FatalError: 如果类型错误（致命错误）
        """
        if not isinstance(value, expected_type):
            raise FatalError(f"{value_name}类型错误: 期望{expected_type}, 实际{type(value)}")
        return True


# ============================================
# 阿克曼底盘控制类
# ============================================

class AckermannConfig:
    """阿克曼底盘配置"""
    def __init__(self):
        # PDF中的默认参数
        self.wheelbase = 0.145      # 轴距 (m)
        self.track_width = 0.133    # 轮距 (m)
        self.wheel_diameter = 0.067 # 轮子直径 (m)
        
        # 控制参数
        self.max_linear_speed = 0.6      # 最大线速度 (m/s)
        self.max_angular_speed = 1.0     # 最大角速度 (rad/s)
        self.max_steering_angle = 29.0   # 最大转向角度 (度)
        
        # 电机映射
        self.left_rear_motor_id = 3      # 左后电机
        self.right_rear_motor_id = 4     # 右后电机
        
        # 舵机参数 (阿克曼转向)
        self.steering_servo_id = 1       # 转向舵机ID
        self.servo_neutral = 1500        # 舵机中位
        self.servo_range = 1000          # 舵机转动范围

class AckermannKinematics:
    """阿克曼运动学计算"""
    
    def __init__(self, config=None):
        self.config = config if config else AckermannConfig()
        self.error_handler = ErrorHandler()
        self.module_name = "AckermannKinematics"
    
    def calculate_steering_angle(self, linear_speed, angular_speed):
        """计算转向角度"""
        try:
            if abs(linear_speed) < 1e-8 or abs(angular_speed) < 1e-8:
                return 0.0
            
            theta = math.atan(self.config.wheelbase * angular_speed / linear_speed)
            max_steering_rad = math.radians(self.config.max_steering_angle)
            return max(-max_steering_rad, min(max_steering_rad, theta))
            
        except Exception as e:
            return self.error_handler.handle_error(e, fatal=False, 
                                                 module_name=self.module_name,
                                                 operation="计算转向角度")
    
    def calculate_wheel_speeds(self, linear_speed, angular_speed):
        """计算各轮速度"""
        try:
            if abs(linear_speed) < 1e-8 and abs(angular_speed) < 1e-8:
                return {
                    self.config.left_rear_motor_id: 0.0,
                    self.config.right_rear_motor_id: 0.0
                }
            
            steering_angle = self.calculate_steering_angle(linear_speed, angular_speed)
            
            if abs(steering_angle) > 1e-8:
                # 阿克曼转向
                tan_theta = math.tan(steering_angle)
                VL = linear_speed * (1 - self.config.track_width * tan_theta / (2 * self.config.wheelbase))
                VR = linear_speed * (1 + self.config.track_width * tan_theta / (2 * self.config.wheelbase))
            else:
                # 直线行驶
                VL = linear_speed
                VR = linear_speed
            
            return {
                self.config.left_rear_motor_id: VL,
                self.config.right_rear_motor_id: VR
            }
            
        except Exception as e:
            return self.error_handler.handle_error(e, fatal=False,
                                                 module_name=self.module_name,
                                                 operation="计算轮速")
    
    def calculate_servo_pulse(self, steering_angle_rad):
        """计算舵机脉冲宽度"""
        try:
            steering_angle_deg = math.degrees(steering_angle_rad)
            max_steering_deg = self.config.max_steering_angle
            steering_angle_deg = max(-max_steering_deg, min(max_steering_deg, steering_angle_deg))
            
            servo_pulse = self.config.servo_neutral + int(
                self.config.servo_range * steering_angle_deg / 180.0
            )
            
            # 验证范围（致命错误）
            self.error_handler.validate_range(servo_pulse, 1000, 2000, "舵机脉冲")
            
            return servo_pulse
            
        except FatalError:
            raise  # 致命错误直接抛出
        except Exception as e:
            return self.error_handler.handle_error(e, fatal=False,
                                                 module_name=self.module_name,
                                                 operation="计算舵机脉冲")
    
    def speed_mps_to_rps(self, speed_mps):
        """m/s 转 rps"""
        try:
            if abs(speed_mps) < 1e-8:
                return 0.0
            circumference = math.pi * self.config.wheel_diameter
            return speed_mps / circumference
            
        except Exception as e:
            return self.error_handler.handle_error(e, fatal=False,
                                                 module_name=self.module_name,
                                                 operation="速度单位转换")

class AckermannState(Enum):
    """阿克曼底盘状态"""
    IDLE = 0
    MOVING = 1
    TURNING = 2
    BRAKING = 3
    EMERGENCY_STOP = 4

class AckermannController:
    """阿克曼底盘控制器"""
    
    def __init__(self, board, config=None):
        self.board = board
        self.config = config if config else AckermannConfig()
        self.kinematics = AckermannKinematics(self.config)
        self.error_handler = ErrorHandler()
        self.module_name = "AckermannController"
        
        # 状态变量
        self.state = AckermannState.IDLE
        self.current_linear = 0.0
        self.current_angular = 0.0
        self.target_linear = 0.0
        self.target_angular = 0.0
        
        # 控制参数
        self.acceleration = 0.5
        self.deceleration = 0.8
        self.steering_rate = math.radians(30)
        
        # 错误检测
        self.error_count = 0
        self.max_error_count = 10
        self.last_success_time = time.time()
        self.communication_timeout = 1.0  # 秒
        
        # 控制标志
        self.is_running = True
        self.emergency_stop_flag = False
        self.communication_ok = True
        
        # 启动控制线程
        self.control_thread = threading.Thread(target=self._control_loop, daemon=True)
        self.control_thread.start()
        
        logger.info(f"{self.module_name} 初始化完成")
    
    def _check_communication_timeout(self):
        """检查通信超时"""
        current_time = time.time()
        if current_time - self.last_success_time > self.communication_timeout:
            if self.communication_ok:
                logger.warning(f"{self.module_name} 通信超时")
                self.communication_ok = False
            return False
        return True
    
    def _update_success_time(self):
        """更新成功通信时间"""
        self.last_success_time = time.time()
        if not self.communication_ok:
            logger.info(f"{self.module_name} 通信恢复")
            self.communication_ok = True
    
    def _validate_motor_speed(self, speed):
        """验证电机速度值（致命错误检查）"""
        try:
            # 类型检查
            self.error_handler.validate_type(speed, (int, float), "电机速度")
            
            # 范围检查
            self.error_handler.validate_range(abs(speed), 0, 1.0, "电机速度绝对值")
            
            return True
            
        except FatalError:
            raise
    
    def _validate_servo_pulse(self, pulse):
        """验证舵机脉冲值（致命错误检查）"""
        try:
            # 类型检查
            self.error_handler.validate_type(pulse, (int, float), "舵机脉冲")
            
            # 范围检查
            self.error_handler.validate_range(pulse, 500, 2500, "舵机脉冲")
            
            return True
            
        except FatalError:
            raise
    
    def _control_loop(self):
        """控制循环"""
        while self.is_running:
            if self.emergency_stop_flag:
                try:
                    self._stop_all_motors()
                except Exception as e:
                    logger.error(f"{self.module_name} 紧急停止时出错: {e}")
                time.sleep(0.02)
                continue
            
            # 检查通信状态
            if not self._check_communication_timeout():
                time.sleep(0.02)
                continue
            
            # 平滑速度变化
            try:
                linear_diff = self.target_linear - self.current_linear
                if abs(linear_diff) > 0.001:
                    if linear_diff > 0:
                        self.current_linear += min(linear_diff, self.acceleration * 0.02)
                    else:
                        self.current_linear += max(linear_diff, -self.deceleration * 0.02)
                
                angular_diff = self.target_angular - self.current_angular
                if abs(angular_diff) > 0.001:
                    max_change = self.steering_rate * 0.02
                    if angular_diff > 0:
                        self.current_angular += min(angular_diff, max_change)
                    else:
                        self.current_angular += max(angular_diff, -max_change)
                
                # 生成并发送控制命令
                self._send_control_commands()
                
                # 更新状态
                self._update_state()
                
            except FatalError as e:
                self.error_count += 1
                if self.error_count > self.max_error_count:
                    logger.critical(f"{self.module_name} 致命错误过多，进入紧急停止: {e}")
                    self.emergency_stop()
                else:
                    logger.error(f"{self.module_name} 控制循环致命错误: {e}")
            except Exception as e:
                # 普通错误
                logger.warning(f"{self.module_name} 控制循环普通错误: {e}")
                self.error_count += 1
            
            time.sleep(0.02)
    
    def _send_control_commands(self):
        """发送控制命令"""
        try:
            # 计算轮速
            wheel_speeds = self.kinematics.calculate_wheel_speeds(
                self.current_linear, self.current_angular
            )
            
            # 计算舵机脉冲
            steering_angle = self.kinematics.calculate_steering_angle(
                self.current_linear, self.current_angular
            )
            servo_pulse = self.kinematics.calculate_servo_pulse(steering_angle)
            
            # 验证舵机脉冲（致命错误检查）
            self._validate_servo_pulse(servo_pulse)
            
            # 发送舵机命令
            try:
                result = self.board.pwm_servo_set_position(0.1, [[self.config.steering_servo_id, servo_pulse]])
                # 验证响应（致命错误检查）
                self.error_handler.validate_response(result, "发送舵机命令")
                self._update_success_time()
                logger.debug(f"{self.module_name} 舵机命令发送成功")
            except Exception as e:
                raise CommunicationError(f"发送舵机命令失败: {e}")
            
            # 发送电机命令
            motor_commands = []
            for motor_id, speed_mps in wheel_speeds.items():
                speed_rps = self.kinematics.speed_mps_to_rps(speed_mps)
                # 简单归一化
                normalized_speed = speed_rps / 10.0
                normalized_speed = max(-1.0, min(1.0, normalized_speed))
                
                # 验证电机速度（致命错误检查）
                self._validate_motor_speed(normalized_speed)
                
                motor_commands.append([motor_id, normalized_speed])
            
            try:
                result = self.board.set_motor_speed(motor_commands)
                # 验证响应（致命错误检查）
                self.error_handler.validate_response(result, "发送电机命令")
                self._update_success_time()
                logger.debug(f"{self.module_name} 电机命令发送成功")
            except Exception as e:
                raise CommunicationError(f"发送电机命令失败: {e}")
            
            self.error_count = 0  # 重置错误计数
            
        except FatalError:
            raise
        except CommunicationError as e:
            raise FatalError(f"通信错误: {e}")
        except Exception as e:
            raise HardwareError(f"发送控制命令时出错: {e}")
    
    def _stop_all_motors(self):
        """停止所有电机"""
        try:
            result = self.board.set_motor_speed([
                [self.config.left_rear_motor_id, 0.0],
                [self.config.right_rear_motor_id, 0.0]
            ])
            # 验证响应（致命错误检查）
            self.error_handler.validate_response(result, "停止电机")
            self._update_success_time()
            logger.debug(f"{self.module_name} 电机停止成功")
            return True
        except FatalError as e:
            logger.error(f"{self.module_name} 停止电机致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 停止电机普通错误: {e}")
            return False
    
    def _update_state(self):
        """更新状态"""
        try:
            if abs(self.current_linear) < 0.001 and abs(self.current_angular) < 0.001:
                self.state = AckermannState.IDLE
            elif abs(self.current_angular) > 0.001:
                self.state = AckermannState.TURNING
            else:
                self.state = AckermannState.MOVING
        except Exception as e:
            logger.warning(f"{self.module_name} 更新状态普通错误: {e}")
    
    def move(self, linear_speed, angular_speed=0.0):
        """移动底盘"""
        if self.emergency_stop_flag:
            logger.warning(f"{self.module_name} 紧急停止状态，无法移动")
            return False
        
        if not self.communication_ok:
            logger.warning(f"{self.module_name} 通信异常，无法移动")
            return False
        
        try:
            # 类型检查（致命错误）
            self.error_handler.validate_type(linear_speed, (int, float), "线速度")
            self.error_handler.validate_type(angular_speed, (int, float), "角速度")
            
            # 限制速度
            self.target_linear = max(-self.config.max_linear_speed, 
                                   min(self.config.max_linear_speed, linear_speed))
            self.target_angular = max(-self.config.max_angular_speed,
                                    min(self.config.max_angular_speed, angular_speed))
            
            logger.info(f"{self.module_name} 设置速度: 线性={self.target_linear:.2f}m/s, 角速度={self.target_angular:.2f}rad/s")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} 移动命令致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 移动命令普通错误: {e}")
            return False
    
    def stop(self, braking=True):
        """停止底盘"""
        try:
            self.target_linear = 0.0
            self.target_angular = 0.0
            
            if not braking:
                self.current_linear = 0.0
                self.current_angular = 0.0
                return self._stop_all_motors()
            return True
            
        except Exception as e:
            logger.warning(f"{self.module_name} 停止底盘普通错误: {e}")
            return False
    
    def emergency_stop(self):
        """紧急停止"""
        try:
            self.emergency_stop_flag = True
            self.target_linear = 0.0
            self.target_angular = 0.0
            self.current_linear = 0.0
            self.current_angular = 0.0
            self.state = AckermannState.EMERGENCY_STOP
            
            success = self._stop_all_motors()
            if success:
                logger.warning(f"{self.module_name} 紧急停止完成")
            else:
                logger.error(f"{self.module_name} 紧急停止失败")
            
            return success
            
        except Exception as e:
            logger.error(f"{self.module_name} 紧急停止异常: {e}")
            return False
    
    def resume(self):
        """从紧急停止恢复"""
        try:
            if self.emergency_stop_flag:
                self.emergency_stop_flag = False
                self.state = AckermannState.IDLE
                logger.info(f"{self.module_name} 已恢复")
                return True
            return False
            
        except Exception as e:
            logger.warning(f"{self.module_name} 恢复普通错误: {e}")
            return False
    
    def get_status(self):
        """获取状态"""
        try:
            return {
                'state': self.state.name,
                'linear_speed': self.current_linear,
                'angular_speed': self.current_angular,
                'target_linear': self.target_linear,
                'target_angular': self.target_angular,
                'emergency_stop': self.emergency_stop_flag,
                'communication_ok': self.communication_ok,
                'error_count': self.error_count
            }
        except Exception as e:
            logger.warning(f"{self.module_name} 获取状态普通错误: {e}")
            return None
    
    def get_communication_status(self):
        """获取通信状态"""
        try:
            return {
                'communication_ok': self.communication_ok,
                'last_success_time': self.last_success_time,
                'time_since_last_success': time.time() - self.last_success_time,
                'error_count': self.error_count
            }
        except Exception as e:
            logger.warning(f"{self.module_name} 获取通信状态普通错误: {e}")
            return None
    
    def shutdown(self):
        """关闭控制器"""
        try:
            self.is_running = False
            self.stop(braking=False)
            time.sleep(0.1)
            logger.info(f"{self.module_name} 已关闭")
            return True
        except Exception as e:
            logger.warning(f"{self.module_name} 关闭普通错误: {e}")
            return False


# ============================================
# 舵机控制器类
# ============================================

class ServoController:
    """舵机控制器"""
    
    def __init__(self, board):
        self.board = board
        self.error_handler = ErrorHandler()
        self.module_name = "ServoController"
        self.timeout = 1.0  # 秒
        self.error_count = 0
    
    def _validate_servo_params(self, servo_id, position, duration):
        """验证舵机参数（致命错误检查）"""
        try:
            # 检查舵机ID
            self.error_handler.validate_type(servo_id, int, "舵机ID")
            self.error_handler.validate_range(servo_id, 0, 255, "舵机ID")  # 假设最大255
            
            # 检查位置
            self.error_handler.validate_type(position, int, "舵机位置")
            self.error_handler.validate_range(position, 0, 1000, "舵机位置")
            
            # 检查持续时间
            self.error_handler.validate_type(duration, (int, float), "持续时间")
            self.error_handler.validate_range(duration, 0.01, 10.0, "持续时间")
            
            return True
            
        except FatalError:
            raise
    
    def pwm_servo_move(self, servo_id, position, duration=0.5):
        """移动PWM舵机"""
        try:
            # 参数验证（致命错误检查）
            self._validate_servo_params(servo_id, position, duration)
            
            logger.info(f"{self.module_name} PWM舵机 {servo_id} -> 位置: {position}, 时长: {duration}s")
            result = self.board.pwm_servo_set_position(duration, [[servo_id, position]])
            
            # 响应验证（致命错误检查）
            self.error_handler.validate_response(result, "PWM舵机移动")
            
            logger.info(f"{self.module_name} PWM舵机移动完成")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} PWM舵机移动致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} PWM舵机移动普通错误: {e}")
            return False
    
    def bus_servo_move(self, servo_id, position, duration=1.0):
        """移动总线舵机"""
        try:
            # 参数验证（致命错误检查）
            self._validate_servo_params(servo_id, position, duration)
            
            logger.info(f"{self.module_name} 总线舵机 {servo_id} -> 位置: {position}, 时长: {duration}s")
            result = self.board.bus_servo_set_position(duration, [[servo_id, position]])
            
            # 响应验证（致命错误检查）
            self.error_handler.validate_response(result, "总线舵机移动")
            
            logger.info(f"{self.module_name} 总线舵机移动完成")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} 总线舵机移动致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 总线舵机移动普通错误: {e}")
            return False
    
    def bus_servo_move_multi(self, positions, duration=1.0):
        """同时移动多个总线舵机"""
        try:
            # 参数验证（致命错误检查）
            if not isinstance(positions, list) or len(positions) == 0:
                raise FatalError("舵机位置列表无效")
            
            for pos in positions:
                if not isinstance(pos, list) or len(pos) != 2:
                    raise FatalError(f"舵机位置格式错误: {pos}")
                self._validate_servo_params(pos[0], pos[1], duration)
            
            logger.info(f"{self.module_name} 多个总线舵机移动: {positions}, 时长: {duration}s")
            result = self.board.bus_servo_set_position(duration, positions)
            
            # 响应验证（致命错误检查）
            self.error_handler.validate_response(result, "多舵机移动")
            
            logger.info(f"{self.module_name} 多舵机移动完成")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} 多舵机移动致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 多舵机移动普通错误: {e}")
            return False
    
    def bus_servo_stop(self, servo_ids):
        """停止总线舵机"""
        try:
            # 参数验证（致命错误检查）
            if not isinstance(servo_ids, list) or len(servo_ids) == 0:
                raise FatalError("舵机ID列表无效")
            
            for servo_id in servo_ids:
                self.error_handler.validate_type(servo_id, int, "舵机ID")
                self.error_handler.validate_range(servo_id, 0, 255, "舵机ID")
            
            logger.info(f"{self.module_name} 停止总线舵机: {servo_ids}")
            result = self.board.bus_servo_stop(servo_ids)
            
            # 响应验证（致命错误检查）
            self.error_handler.validate_response(result, "舵机停止")
            
            logger.info(f"{self.module_name} 舵机停止完成")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} 舵机停止致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 舵机停止普通错误: {e}")
            return False
    
    def bus_servo_enable_torque(self, servo_id, enable=True):
        """启用/禁用舵机扭矩"""
        try:
            # 参数验证（致命错误检查）
            self.error_handler.validate_type(servo_id, int, "舵机ID")
            self.error_handler.validate_range(servo_id, 0, 255, "舵机ID")
            self.error_handler.validate_type(enable, bool, "扭矩状态")
            
            status = "启用" if enable else "禁用"
            logger.info(f"{self.module_name} {status}总线舵机 {servo_id} 扭矩")
            result = self.board.bus_servo_enable_torque(servo_id, enable)
            
            # 响应验证（致命错误检查）
            self.error_handler.validate_response(result, "舵机扭矩设置")
            
            logger.info(f"{self.module_name} 舵机扭矩{status}完成")
            return True
            
        except FatalError as e:
            logger.error(f"{self.module_name} 舵机扭矩设置致命错误: {e}")
            return False
        except Exception as e:
            logger.warning(f"{self.module_name} 舵机扭矩设置普通错误: {e}")
            return False
    
    def bus_servo_read_info(self, servo_id):
        """读取舵机信息（普通错误处理）"""
        try:
            # 参数验证（致命错误检查）
            self.error_handler.validate_type(servo_id, int, "舵机ID")
            self.error_handler.validate_range(servo_id, 0, 255, "舵机ID")
            
            logger.info(f"{self.module_name} 读取舵机 {servo_id} 信息")
            
            info = {}
            has_valid_data = False
            
            # 读取位置（普通错误）
            try:
                pos = self.board.bus_servo_read_position(servo_id)
                if pos is not None and isinstance(pos, (int, float)):
                    info['position'] = pos
                    has_valid_data = True
                    logger.debug(f"{self.module_name} 舵机 {servo_id} 位置: {pos}")
                else:
                    logger.warning(f"{self.module_name} 舵机 {servo_id} 位置读取失败或无响应")
            except Exception as e:
                logger.warning(f"{self.module_name} 读取舵机位置普通错误: {e}")
            
            # 读取电压（普通错误）
            try:
                vin = self.board.bus_servo_read_vin(servo_id)
                if vin is not None and isinstance(vin, (int, float)):
                    if vin < 0 or vin > 20000:  # 合理范围检查
                        logger.warning(f"{self.module_name} 舵机 {servo_id} 电压异常: {vin} mV")
                    else:
                        info['voltage'] = vin
                        has_valid_data = True
                        logger.debug(f"{self.module_name} 舵机 {servo_id} 电压: {vin} mV")
                else:
                    logger.warning(f"{self.module_name} 舵机 {servo_id} 电压读取失败或无响应")
            except Exception as e:
                logger.warning(f"{self.module_name} 读取舵机电压普通错误: {e}")
            
            # 读取温度（普通错误）
            try:
                temp = self.board.bus_servo_read_temp(servo_id)
                if temp is not None and isinstance(temp, (int, float)):
                    if temp < -20 or temp > 100:  # 合理范围检查
                        logger.warning(f"{self.module_name} 舵机 {servo_id} 温度异常: {temp} °C")
                    else:
                        info['temperature'] = temp
                        has_valid_data = True
                        logger.debug(f"{self.module_name} 舵机 {servo_id} 温度: {temp} °C")
                else:
                    logger.warning(f"{self.module_name} 舵机 {servo_id} 温度读取失败或无响应")
            except Exception as e:
                logger.warning(f"{self.module_name} 读取舵机温度普通错误: {e}")
            
            # 读取扭矩状态（普通错误）
            try:
                torque = self.board.bus_servo_read_torque_state(servo_id)
                if torque is not None and isinstance(torque, bool):
                    info['torque_enabled'] = torque
                    has_valid_data = True
                    logger.debug(f"{self.module_name} 舵机 {servo_id} 扭矩: {'启用' if torque else '禁用'}")
                else:
                    logger.warning(f"{self.module_name} 舵机 {servo_id} 扭矩状态读取失败或无响应")
            except Exception as e:
                logger.warning(f"{self.module_name} 读取舵机扭矩状态普通错误: {e}")
            
            if not has_valid_data:
                logger.warning(f"{self.module_name} 未读取到舵机 {servo_id} 的有效信息")
            
            return info
            
        except FatalError as e:
            logger.error(f"{self.module_name} 读取舵机信息致命错误: {e}")
            return None
        except Exception as e:
            logger.warning(f"{self.module_name} 读取舵机信息普通错误: {e}")
            return None


# ============================================
# 机器人主控制器类
# ============================================

class RobotController:
    """机器人主控制器"""
    
    def __init__(self, device="/dev/rrc", baudrate=1000000, timeout=5.0):
        """初始化机器人控制器"""
        logger.info("=" * 50)
        logger.info("机器人综合控制器初始化")
        logger.info("=" * 50)
        
        self.device = device
        self.baudrate = baudrate
        self.timeout = timeout
        self.connection_time = None
        self.last_heartbeat = None
        self.error_handler = ErrorHandler()
        self.module_name = "RobotController"
        
        self.error_history = deque(maxlen=100)  # 保存最近100个错误
        
        try:
            # 1. 初始化控制板
            logger.info(f"{self.module_name} 连接控制板: {device}, 波特率: {baudrate}")
            start_time = time.time()
            self.board = Board(device=device, baudrate=baudrate)
            self.board.enable_reception(True)
            
            # 测试连接（致命错误检查）
            test_result = self._test_connection()
            if not test_result:
                raise FatalError("控制板连接测试失败")
            
            self.connection_time = time.time()
            self.last_heartbeat = time.time()
            elapsed_time = time.time() - start_time
            logger.info(f"{self.module_name} 控制板连接成功 (耗时: {elapsed_time:.2f}s)")
            time.sleep(0.5)
            
            # 2. 初始化阿克曼控制器
            logger.info(f"{self.module_name} 初始化阿克曼底盘...")
            self.ackermann = AckermannController(self.board)
            
            # 3. 初始化舵机控制器
            logger.info(f"{self.module_name} 初始化舵机控制器...")
            self.servo = ServoController(self.board)
            
            # 4. 启动心跳监测线程
            self.heartbeat_thread = threading.Thread(target=self._heartbeat_monitor, daemon=True)
            self.heartbeat_thread.start()
            
            # 5. 其他初始化
            self.is_connected = True
            logger.info(f"{self.module_name} 初始化完成")
            logger.info("=" * 50)
            
        except FatalError as e:
            logger.critical(f"{self.module_name} 初始化致命错误: {e}")
            self.is_connected = False
            self._log_error(f"初始化致命错误: {e}")
            raise
        except Exception as e:
            logger.critical(f"{self.module_name} 初始化异常: {e}")
            self.is_connected = False
            self._log_error(f"初始化异常: {e}")
            raise ConnectionError(f"初始化失败: {e}")
    
    def _log_error(self, error_msg):
        """记录错误"""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        self.error_history.append(f"[{timestamp}] {error_msg}")
    
    def _test_connection(self):
        """测试连接（致命错误检查）"""
        try:
            # 尝试读取电池电压（普通错误）
            battery = None
            try:
                battery = self.board.get_battery()
                if battery is not None and isinstance(battery, (int, float)):
                    if battery < 0 or battery > 20000:  # 合理范围检查
                        logger.warning(f"{self.module_name} 电池电压异常: {battery} mV")
                    else:
                        logger.info(f"{self.module_name} 电池电压: {battery} mV")
                        return True
                else:
                    logger.warning(f"{self.module_name} 电池电压: 无效数据格式或无响应")
            except Exception as e:
                logger.warning(f"{self.module_name} 读取电池电压普通错误: {e}")
            
            # 尝试读取按键状态作为备选测试（普通错误）
            try:
                button = self.board.get_button()
                if button is not None:
                    logger.info(f"{self.module_name} 连接测试通过")
                    return True
            except Exception as e:
                logger.warning(f"{self.module_name} 读取按键状态普通错误: {e}")
            
            # 如果都失败，检查是否有任一响应
            if battery is not None:
                logger.info(f"{self.module_name} 连接测试部分通过")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"{self.module_name} 连接测试异常: {e}")
            return False
    
    def _heartbeat_monitor(self):
        """心跳监测"""
        while self.is_connected:
            try:
                current_time = time.time()
                
                # 定期检查连接状态
                if current_time - self.last_heartbeat > 10:  # 每10秒检查一次
                    battery = self.get_battery()
                    if battery is not None:
                        self.last_heartbeat = current_time
                        logger.debug(f"{self.module_name} 心跳检测正常")
                    else:
                        logger.warning(f"{self.module_name} 心跳检测失败")
                
                # 检查阿克曼控制器通信状态
                if hasattr(self, 'ackermann'):
                    comm_status = self.ackermann.get_communication_status()
                    if comm_status and not comm_status['communication_ok']:
                        logger.warning(f"{self.module_name} 底盘通信异常，上次成功: {comm_status['time_since_last_success']:.1f}秒前")
                
                time.sleep(1)
                
            except Exception as e:
                logger.warning(f"{self.module_name} 心跳监测普通错误: {e}")
                time.sleep(5)
    
    def check_health(self):
        """检查系统健康状态（普通错误处理）"""
        try:
            health_status = {
                'connected': self.is_connected,
                'connection_time': self.connection_time,
                'last_heartbeat': self.last_heartbeat,
                'uptime': time.time() - (self.connection_time if self.connection_time else 0),
                'error_count': len(self.error_history)
            }
            
            if hasattr(self, 'ackermann'):
                chassis_status = self.ackermann.get_status()
                comm_status = self.ackermann.get_communication_status()
                if chassis_status:
                    health_status.update(chassis_status)
                if comm_status:
                    health_status.update(comm_status)
            
            logger.debug(f"{self.module_name} 健康状态检查完成")
            return health_status
            
        except Exception as e:
            logger.warning(f"{self.module_name} 检查健康状态普通错误: {e}")
            return None
    
    def get_error_history(self, limit=10):
        """获取错误历史"""
        return list(self.error_history)[-limit:]
    
    # ===== 底盘控制方法 =====
    
    def move(self, linear_speed, angular_speed=0.0):
        """移动底盘"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法移动")
            return False
        
        try:
            result = self.ackermann.move(linear_speed, angular_speed)
            if not result:
                self._log_error(f"移动失败: 线性={linear_speed}, 角速度={angular_speed}")
            return result
        except Exception as e:
            error_msg = f"移动异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def stop(self):
        """停止底盘"""
        try:
            result = self.ackermann.stop()
            if not result:
                self._log_error("停止失败")
            return result
        except Exception as e:
            error_msg = f"停止异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def emergency_stop(self):
        """紧急停止"""
        try:
            result = self.ackermann.emergency_stop()
            if not result:
                self._log_error("紧急停止失败")
            return result
        except Exception as e:
            error_msg = f"紧急停止异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def resume(self):
        """恢复"""
        try:
            result = self.ackermann.resume()
            if not result:
                self._log_error("恢复失败")
            return result
        except Exception as e:
            error_msg = f"恢复异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def get_chassis_status(self):
        """获取底盘状态"""
        try:
            return self.ackermann.get_status()
        except Exception as e:
            logger.warning(f"{self.module_name} 获取底盘状态普通错误: {e}")
            return None
    
    # ===== 舵机控制方法 =====
    
    def pwm_servo_move(self, servo_id, position, duration=0.5):
        """移动PWM舵机"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法控制舵机")
            return False
        
        try:
            return self.servo.pwm_servo_move(servo_id, position, duration)
        except Exception as e:
            error_msg = f"PWM舵机移动异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def bus_servo_move(self, servo_id, position, duration=1.0):
        """移动总线舵机"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法控制舵机")
            return False
        
        try:
            return self.servo.bus_servo_move(servo_id, position, duration)
        except Exception as e:
            error_msg = f"总线舵机移动异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def bus_servo_move_multi(self, positions, duration=1.0):
        """同时移动多个总线舵机"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法控制舵机")
            return False
        
        try:
            return self.servo.bus_servo_move_multi(positions, duration)
        except Exception as e:
            error_msg = f"多舵机移动异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def bus_servo_stop(self, servo_ids):
        """停止总线舵机"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法控制舵机")
            return False
        
        try:
            return self.servo.bus_servo_stop(servo_ids)
        except Exception as e:
            error_msg = f"舵机停止异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def bus_servo_enable_torque(self, servo_id, enable=True):
        """启用/禁用舵机扭矩"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法控制舵机")
            return False
        
        try:
            return self.servo.bus_servo_enable_torque(servo_id, enable)
        except Exception as e:
            error_msg = f"舵机扭矩设置异常: {e}"
            logger.error(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return False
    
    def bus_servo_read_info(self, servo_id):
        """读取舵机信息（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取舵机信息")
            return None
        
        try:
            return self.servo.bus_servo_read_info(servo_id)
        except Exception as e:
            error_msg = f"读取舵机信息异常: {e}"
            logger.warning(f"{self.module_name} {error_msg}")
            self._log_error(error_msg)
            return None
    
    # ===== 传感器读取方法（普通错误处理）=====
    
    def get_battery(self):
        """获取电池电压（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取电池电压")
            return None
        
        try:
            voltage = self.board.get_battery()
            if voltage is None:
                logger.warning(f"{self.module_name} 电池电压无响应")
                return None
            
            if not isinstance(voltage, (int, float)):
                logger.warning(f"{self.module_name} 电池电压数据格式错误: {type(voltage)}")
                return None
            
            # 范围检查
            if voltage < 0 or voltage > 20000:  # 0-20V 合理范围
                logger.warning(f"{self.module_name} 电池电压异常: {voltage} mV")
            
            logger.debug(f"{self.module_name} 读取电池电压: {voltage} mV")
            return voltage
            
        except Exception as e:
            logger.warning(f"{self.module_name} 读取电池电压普通错误: {e}")
            self._log_error(f"读取电池电压失败: {e}")
            return None
    
    def get_imu(self):
        """获取IMU数据（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取IMU数据")
            return None
        
        try:
            imu_data = self.board.get_imu()
            if imu_data is None:
                logger.warning(f"{self.module_name} IMU数据无响应")
                return None
            
            if not isinstance(imu_data, (list, tuple)) or len(imu_data) < 6:
                logger.warning(f"{self.module_name} IMU数据格式错误")
                return None
            
            logger.debug(f"{self.module_name} 读取IMU数据完成")
            return imu_data
            
        except Exception as e:
            logger.warning(f"{self.module_name} 读取IMU数据普通错误: {e}")
            return None
    
    def get_button(self):
        """获取按键状态（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取按键状态")
            return None
        
        try:
            button = self.board.get_button()
            if button is None:
                logger.warning(f"{self.module_name} 按键状态无响应")
                return None
            
            logger.debug(f"{self.module_name} 读取按键状态完成")
            return button
            
        except Exception as e:
            logger.warning(f"{self.module_name} 读取按键状态普通错误: {e}")
            return None
    
    def get_gamepad(self):
        """获取手柄数据（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取手柄数据")
            return None
        
        try:
            gamepad = self.board.get_gamepad()
            if gamepad is None:
                logger.warning(f"{self.module_name} 手柄数据无响应")
                return None
            
            logger.debug(f"{self.module_name} 读取手柄数据完成")
            return gamepad
            
        except Exception as e:
            logger.warning(f"{self.module_name} 读取手柄数据普通错误: {e}")
            return None
    
    def get_sbus(self):
        """获取SBus数据（普通错误处理）"""
        if not self.is_connected:
            logger.warning(f"{self.module_name} 连接未建立，无法读取SBus数据")
            return None
        
        try:
            sbus = self.board.get_sbus()
            if sbus is None:
                logger.warning(f"{self.module_name} SBus数据无响应")
                return None
            
            logger.debug(f"{self.module_name} 读取SBus数据完成")
            return sbus
            
        except Exception as e:
            logger.warning(f"{self.module_name} 读取SBus数据普通错误: {e}")
            return None
    
    # ===== 其他控制方法 =====
    
    def set_led(self, on_time, off_time, repeat=1, led_id=1):
        """控制LED灯"""
        try:
            self.board.set_led(on_time, off_time, repeat, led_id)
            logger.debug(f"{self.module_name} 设置LED完成")
            return True
        except Exception as e:
            logger.warning(f"{self.module_name} 设置LED普通错误: {e}")
            return False
    
    def set_buzzer(self, freq, on_time, off_time, repeat=1):
        """控制蜂鸣器"""
        try:
            self.board.set_buzzer(freq, on_time, off_time, repeat)
            logger.debug(f"{self.module_name} 设置蜂鸣器完成")
            return True
        except Exception as e:
            logger.warning(f"{self.module_name} 设置蜂鸣器普通错误: {e}")
            return False
    
    def set_rgb(self, pixels):
        """设置RGB灯"""
        try:
            self.board.set_rgb(pixels)
            logger.debug(f"{self.module_name} 设置RGB灯完成")
            return True
        except Exception as e:
            logger.warning(f"{self.module_name} 设置RGB灯普通错误: {e}")
            return False
    
    def set_oled_text(self, line, text):
        """设置OLED显示文本"""
        try:
            self.board.set_oled_text(line, text)
            logger.debug(f"{self.module_name} 设置OLED文本完成")
            return True
        except Exception as e:
            logger.warning(f"{self.module_name} 设置OLED文本普通错误: {e}")
            return False
    
    # ===== 演示方法 =====
    
    def demo_chassis(self):
        """底盘演示"""
        logger.info(f"{self.module_name} 开始底盘演示")
        
        try:
            print("1. 前进2秒...")
            if not self.move(0.2, 0):
                logger.error("前进失败")
                return False
            time.sleep(2)
            
            print("2. 左转1.5秒...")
            if not self.move(0.15, 0.3):
                logger.error("左转失败")
                self.stop()
                return False
            time.sleep(1.5)
            
            print("3. 右转1.5秒...")
            if not self.move(0.15, -0.3):
                logger.error("右转失败")
                self.stop()
                return False
            time.sleep(1.5)
            
            print("4. 后退1秒...")
            if not self.move(-0.15, 0):
                logger.error("后退失败")
                self.stop()
                return False
            time.sleep(1)
            
            print("5. 停止...")
            if not self.stop():
                logger.error("停止失败")
                return False
            
            status = self.get_chassis_status()
            logger.info(f"底盘状态: {status}")
            logger.info(f"{self.module_name} 底盘演示完成")
            return True
            
        except Exception as e:
            logger.error(f"{self.module_name} 底盘演示异常: {e}")
            self.stop()
            return False
    
    def shutdown(self):
        """关闭控制器"""
        logger.info(f"{self.module_name} 正在关闭机器人控制器...")
        
        try:
            if hasattr(self, 'ackermann'):
                self.ackermann.shutdown()
            
            if hasattr(self, 'board'):
                self.board.close()
            
            self.is_connected = False
            logger.info(f"{self.module_name} 已关闭")
            return True
            
        except Exception as e:
            logger.error(f"{self.module_name} 关闭异常: {e}")
            return False


# ============================================
# 测试和演示程序
# ============================================

def run_demo():
    """运行演示程序"""
    logger.info("=" * 60)
    logger.info("机器人综合控制演示")
    logger.info("=" * 60)
    
    try:
        # 创建机器人控制器
        robot = RobotController()
        
        # 运行各个演示
        if not robot.demo_chassis():
            logger.error("底盘演示失败")
            robot.shutdown()
            return
        
        time.sleep(1)
        
        # 综合演示
        logger.info("=== 综合演示 ===")
        
        # 前进并控制舵机
        print("前进并控制舵机...")
        if not robot.move(0.1, 0):
            logger.error("前进失败")
        if not robot.bus_servo_move(1, 200, 1.0):
            logger.warning("舵机移动失败")
        time.sleep(1)
        
        # 停止
        print("停止...")
        if not robot.stop():
            logger.error("停止失败")
        
        logger.info("✓ 所有演示完成！")
        
        # 关闭
        robot.shutdown()
        
    except KeyboardInterrupt:
        logger.warning("演示被用户中断")
        if 'robot' in locals():
            robot.shutdown()
    except Exception as e:
        logger.error(f"演示出错: {e}")
        import traceback
        traceback.print_exc()
        if 'robot' in locals():
            robot.shutdown()

def simple_test():
    """简单测试"""
    logger.info("简单测试模式")
    
    try:
        robot = RobotController()
        
        # 前进测试
        print("前进测试...")
        if not robot.move(0.1, 0):
            logger.error("前进测试失败")
            robot.shutdown()
            return
        time.sleep(1)
        
        print("停止...")
        if not robot.stop():
            logger.error("停止测试失败")
        time.sleep(0.5)
        
        robot.shutdown()
        logger.info("✓ 简单测试完成")
        
    except Exception as e:
        logger.error(f"测试失败: {e}")
        import traceback
        traceback.print_exc()

def interactive_mode():
    """交互式控制模式"""
    print("交互式控制模式")
    print("命令列表:")
    print("  m [线性速度] [角速度] - 移动底盘")
    print("  s - 停止底盘")
    print("  e - 紧急停止")
    print("  r - 恢复")
    print("  ps [舵机ID] [位置] [时长] - 移动PWM舵机")
    print("  bs [舵机ID] [位置] [时长] - 移动总线舵机")
    print("  bsm [舵机1,位置1,舵机2,位置2,...] [时长] - 移动多个总线舵机")
    print("  bst [舵机ID列表] - 停止总线舵机")
    print("  bet [舵机ID] [1/0] - 启用/禁用舵机扭矩")
    print("  info [舵机ID] - 读取舵机信息")
    print("  battery - 读取电池电压")
    print("  imu - 读取IMU数据")
    print("  status - 获取底盘状态")
    print("  health - 获取健康状态")
    print("  errors - 查看错误历史")
    print("  led - 控制LED")
    print("  buzzer - 控制蜂鸣器")
    print("  q - 退出")
    
    try:
        robot = RobotController()
        
        while True:
            cmd = input("\n> ").strip()
            if cmd.lower() == 'q':
                break
            
            parts = cmd.split()
            if len(parts) == 0:
                continue
            
            action = parts[0].lower()
            
            try:
                if action == 'm' and len(parts) >= 3:
                    linear = float(parts[1])
                    angular = float(parts[2])
                    if not robot.move(linear, angular):
                        print("移动失败")
                        
                elif action == 's':
                    if not robot.stop():
                        print("停止失败")
                        
                elif action == 'e':
                    if not robot.emergency_stop():
                        print("紧急停止失败")
                        
                elif action == 'r':
                    if not robot.resume():
                        print("恢复失败")
                        
                elif action == 'ps' and len(parts) >= 4:
                    servo_id = int(parts[1])
                    position = int(parts[2])
                    duration = float(parts[3]) if len(parts) > 3 else 0.5
                    if not robot.pwm_servo_move(servo_id, position, duration):
                        print("PWM舵机移动失败")
                        
                elif action == 'bs' and len(parts) >= 4:
                    servo_id = int(parts[1])
                    position = int(parts[2])
                    duration = float(parts[3]) if len(parts) > 3 else 1.0
                    if not robot.bus_servo_move(servo_id, position, duration):
                        print("总线舵机移动失败")
                        
                elif action == 'bsm' and len(parts) >= 3:
                    positions_str = parts[1]
                    duration = float(parts[2]) if len(parts) > 2 else 1.0
                    positions = []
                    pos_parts = positions_str.split(',')
                    for i in range(0, len(pos_parts), 2):
                        if i+1 < len(pos_parts):
                            positions.append([int(pos_parts[i]), int(pos_parts[i+1])])
                    if not robot.bus_servo_move_multi(positions, duration):
                        print("多舵机移动失败")
                        
                elif action == 'bst' and len(parts) >= 2:
                    servo_ids = [int(id_str) for id_str in parts[1:]]
                    if not robot.bus_servo_stop(servo_ids):
                        print("舵机停止失败")
                        
                elif action == 'bet' and len(parts) >= 3:
                    servo_id = int(parts[1])
                    enable = bool(int(parts[2]))
                    if not robot.bus_servo_enable_torque(servo_id, enable):
                        print("舵机扭矩设置失败")
                        
                elif action == 'info' and len(parts) >= 2:
                    servo_id = int(parts[1])
                    info = robot.bus_servo_read_info(servo_id)
                    if info:
                        print(f"舵机信息: {info}")
                    else:
                        print("读取舵机信息失败")
                        
                elif action == 'battery':
                    voltage = robot.get_battery()
                    if voltage:
                        print(f"电池电压: {voltage} mV")
                    else:
                        print("读取电池电压失败")
                        
                elif action == 'imu':
                    imu_data = robot.get_imu()
                    if imu_data:
                        print(f"加速度: {imu_data[0]:.3f}, {imu_data[1]:.3f}, {imu_data[2]:.3f}")
                        print(f"角速度: {imu_data[3]:.3f}, {imu_data[4]:.3f}, {imu_data[5]:.3f}")
                    else:
                        print("读取IMU数据失败")
                        
                elif action == 'status':
                    status = robot.get_chassis_status()
                    if status:
                        print(f"底盘状态: {status}")
                    else:
                        print("获取底盘状态失败")
                        
                elif action == 'health':
                    health = robot.check_health()
                    if health:
                        print(f"健康状态: {health}")
                    else:
                        print("获取健康状态失败")
                        
                elif action == 'errors':
                    errors = robot.get_error_history()
                    if errors:
                        for error in errors:
                            print(error)
                    else:
                        print("无错误历史")
                        
                elif action == 'led':
                    if not robot.set_led(0.1, 0.9, 1, 1):
                        print("设置LED失败")
                        
                elif action == 'buzzer':
                    if not robot.set_buzzer(1900, 0.05, 0.01, 1):
                        print("设置蜂鸣器失败")
                        
                else:
                    print("未知命令或参数错误")
                    
            except (ValueError, IndexError) as e:
                logger.error(f"参数错误: {e}")
                print(f"参数错误: {e}")
            except Exception as e:
                logger.error(f"执行失败: {e}")
                print(f"执行失败: {e}")
        
        robot.shutdown()
        
    except KeyboardInterrupt:
        print("\n退出交互模式")
        if 'robot' in locals():
            robot.shutdown()
    except Exception as e:
        logger.error(f"交互模式出错: {e}")
        print(f"交互模式出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("机器人综合控制器")
    print("=" * 50)
    print("请选择运行模式:")
    print("1 - 完整演示 (运行所有功能)")
    print("2 - 简单测试 (基础功能测试)")
    print("3 - 交互模式 (命令行控制)")
    print("0 - 退出")
    
    try:
        choice = input("\n请输入选择 (0-3): ").strip()
        
        if choice == "1":
            run_demo()
        elif choice == "2":
            simple_test()
        elif choice == "3":
            interactive_mode()
        elif choice == "0":
            print("再见！")
        else:
            print("无效选择！")
            
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        logger.error(f"程序出错: {e}")
        print(f"程序出错: {e}")
        import traceback
        traceback.print_exc()
   