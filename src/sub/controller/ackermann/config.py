'''
:brief 阿克曼底盘配置类
:desc 定义阿克曼转向底盘的特定配置参数

:author yy
:date 2026/01/05
:version 0.1.0
'''
from dataclasses import dataclass
from ..base import ChassisConfig


@dataclass
class AckermannConfig(ChassisConfig):
    '''
    :brief 阿克曼底盘配置
    :desc 继承基础配置，添加阿克曼特有参数
    '''
    # 阿克曼转向特有参数
    max_steering_angle: float = 29.0    # 最大转向角度 (度)
    steering_servo_id: int = 1          # 转向舵机ID
    servo_neutral: int = 1500           # 舵机中立位置 (μs)
    servo_range: int = 1000             # 舵机脉冲范围 (μs)
    steering_rate: float = 30.0         # 转向速率 (deg/s)
    
    # 电机配置
    left_front_motor_id: int = 1        # 左前轮电机ID
    right_front_motor_id: int = 2       # 右前轮电机ID
