'''
:brief 阿克曼运动学计算
:desc 实现阿克曼转向底盘的运动学计算

:author yy
:date 2026/01/05
:version 0.1.0
'''
import math
from typing import Dict, Optional
from .config import AckermannConfig


class AckermannKinematics:
    '''
    :brief 阿克曼运动学计算类
    :desc 负责转向角度、轮速、舵机脉冲等计算
    '''
    
    def __init__(self, config: AckermannConfig):
        '''
        :brief 初始化运动学计算器
        :param config: 阿克曼配置对象
        '''
        self.config = config
    
    def calculate_steering_angle(self, linear_speed: float, angular_speed: float) -> Optional[float]:
        '''
        :brief 计算转向角度
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return 转向角度 (rad)，计算失败返回None
        '''
        try:
            if abs(linear_speed) < 1e-8 or abs(angular_speed) < 1e-8:
                return 0.0
            
            theta = math.atan(self.config.wheelbase * angular_speed / linear_speed)
            max_steering_rad = math.radians(self.config.max_steering_angle)
            return max(-max_steering_rad, min(max_steering_rad, theta))
            
        except Exception:
            return None
    
    def calculate_wheel_speeds(self, linear_speed: float, angular_speed: float) -> Optional[Dict[int, float]]:
        '''
        :brief 计算各轮速度
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return 电机ID到速度的映射，计算失败返回None
        '''
        try:
            # 如果速度都接近于0，直接返回0速度
            if abs(linear_speed) < 1e-8 and abs(angular_speed) < 1e-8:
                return {
                    self.config.left_rear_motor_id: 0.0,
                    self.config.right_rear_motor_id: 0.0
                }
            
            steering_angle = self.calculate_steering_angle(linear_speed, angular_speed)
            
            # 检查steering_angle是否为None
            if steering_angle is None:
                return None
            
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
            
        except Exception:
            return None
    
    def calculate_servo_pulse(self, steering_angle_rad: float) -> Optional[int]:
        '''
        :brief 计算舵机脉冲宽度
        :param steering_angle_rad: 转向角度 (rad)
        :return 舵机脉冲宽度 (μs)，计算失败返回None
        '''
        try:
            steering_angle_deg = math.degrees(steering_angle_rad)
            max_steering_deg = self.config.max_steering_angle
            steering_angle_deg = max(-max_steering_deg, min(max_steering_deg, steering_angle_deg))
            
            servo_pulse = self.config.servo_neutral + int(
                self.config.servo_range * steering_angle_deg / 180.0
            )
            
            # 验证脉冲范围
            if servo_pulse < 1000 or servo_pulse > 2000:
                return None
            
            return servo_pulse
            
        except Exception:
            return None
    
    def speed_mps_to_rps(self, speed_mps: float) -> float:
        '''
        :brief 速度单位转换：m/s 转 rps (转/秒)
        :param speed_mps: 速度 (m/s)
        :return 速度 (rps)
        '''
        try:
            if abs(speed_mps) < 1e-8:
                return 0.0
            circumference = math.pi * self.config.wheel_diameter
            return speed_mps / circumference
            
        except Exception:
            return 0.0
