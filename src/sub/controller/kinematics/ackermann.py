'''
:brief 阿克曼运动学策略
:desc
    实现阿克曼转向底盘（前轮转向、后轮驱动）的运动学正解与里程计计算。
    算法来源于 ROS2 控制器（bak/src/driver/controller/controller/ackermann.py）。

    阿克曼几何：
        - 前轮负责转向（PWM 舵机），后轮负责驱动（直流电机）
        - 转向角 δ = atan(L × ω / v)，其中 L=轴距, ω=角速度, v=线速度
        - 电机转速 rps = v / (π × d)，其中 d=车轮直径
        - 舵机脉宽 = center + range × (δ / max_angle)

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2026/03/22
        :brief 修复差速：转弯时左右轮速不同（left=v-omega*track/2, right=v+omega*track/2）
    1.0.0 - 2026/03/18
        :brief 从 ChassisController 提取阿克曼运动学，实现策略模式
'''
from __future__ import annotations

import math
import logging
from typing import List, Tuple

from .base import KinematicsBase, KinematicsResult

logger = logging.getLogger(__name__)

# 阿克曼底盘默认参数
DEFAULT_WHEELBASE = 0.145
DEFAULT_TRACK_WIDTH = 0.133
DEFAULT_WHEEL_DIAMETER = 0.067
DEFAULT_MAX_STEERING_ANGLE = 29.0
DEFAULT_MAX_LINEAR_SPEED = 0.6
DEFAULT_MAX_ANGULAR_SPEED = 1.0
DEFAULT_SERVO_NEUTRAL = 1500
DEFAULT_SERVO_RANGE = 500
DEFAULT_STEERING_DIRECTION = 1
DEFAULT_MOTOR_SPEED_FACTOR = 1.0
DEFAULT_LEFT_REAR_MOTOR_ID = 3
DEFAULT_RIGHT_REAR_MOTOR_ID = 4
DEFAULT_STEERING_SERVO_ID = 1


class AckermannKinematics(KinematicsBase):
    '''
    :brief 阿克曼转向运动学
    :desc
        适用于前轮转向、后轮驱动的小车底盘 (PLATFORM_CAR)。
        2 个驱动电机（左后、右后）+ 1 个转向舵机（前桥）。
    '''

    def __init__(self, config: dict) -> None:
        # 参数先声明，由 _load_params 填充
        self.wheelbase: float = DEFAULT_WHEELBASE
        self.track_width: float = DEFAULT_TRACK_WIDTH
        self.wheel_diameter: float = DEFAULT_WHEEL_DIAMETER
        self.max_steering_angle: float = DEFAULT_MAX_STEERING_ANGLE
        self.max_linear_speed: float = DEFAULT_MAX_LINEAR_SPEED
        self.max_angular_speed: float = DEFAULT_MAX_ANGULAR_SPEED
        self.servo_neutral: int = DEFAULT_SERVO_NEUTRAL
        self.servo_range: int = DEFAULT_SERVO_RANGE
        self.steering_direction: int = DEFAULT_STEERING_DIRECTION
        self.motor_speed_factor: float = DEFAULT_MOTOR_SPEED_FACTOR
        self.left_rear_motor_id: int = DEFAULT_LEFT_REAR_MOTOR_ID
        self.right_rear_motor_id: int = DEFAULT_RIGHT_REAR_MOTOR_ID
        self.steering_servo_id: int = DEFAULT_STEERING_SERVO_ID

        super().__init__(config)
        logger.info(
            f"阿克曼运动学初始化完成 "
            f"(wheelbase={self.wheelbase}m, track={self.track_width}m, "
            f"wheel_d={self.wheel_diameter}m)"
        )

    def _load_params(self, config: dict) -> None:
        '''
        :brief 从 controller.json 配置加载阿克曼参数
        :param config: 底盘配置字典（支持嵌套结构）
        '''
        geometry = config.get('geometry', {})
        limits = config.get('limits', {})
        motor = config.get('motor', {})
        servo = config.get('servo', {})

        self.wheelbase = geometry.get('wheelbase', DEFAULT_WHEELBASE)
        self.track_width = geometry.get('track_width', DEFAULT_TRACK_WIDTH)
        self.wheel_diameter = geometry.get('wheel_diameter', DEFAULT_WHEEL_DIAMETER)

        self.max_linear_speed = limits.get('max_linear_speed', DEFAULT_MAX_LINEAR_SPEED)
        self.max_angular_speed = limits.get('max_angular_speed', DEFAULT_MAX_ANGULAR_SPEED)
        self.max_steering_angle = limits.get('max_steering_angle', DEFAULT_MAX_STEERING_ANGLE)

        self.left_rear_motor_id = motor.get('left_rear_id', DEFAULT_LEFT_REAR_MOTOR_ID)
        self.right_rear_motor_id = motor.get('right_rear_id', DEFAULT_RIGHT_REAR_MOTOR_ID)
        self.motor_speed_factor = motor.get('speed_factor', DEFAULT_MOTOR_SPEED_FACTOR)

        self.steering_servo_id = servo.get('steering_id', DEFAULT_STEERING_SERVO_ID)
        self.servo_neutral = servo.get('steering_center', DEFAULT_SERVO_NEUTRAL)
        self.servo_range = servo.get('steering_range', DEFAULT_SERVO_RANGE)
        self.steering_direction = servo.get('steering_direction', DEFAULT_STEERING_DIRECTION)

    def compute(self, linear_speed: float, angular_speed: float) -> KinematicsResult:
        '''
        :brief 阿克曼正运动学
        :desc
            将 (线速度, 角速度) 转换为后轮电机速度和前轮舵机位置。

            算法:
            1. 转向角 δ = atan(L × ω / v)，并夹限到 ±max_angle
            2. 舵机脉宽 = neutral + range × (δ / max_angle)
            3. 差速: left = v - ω × track/2, right = v + ω × track/2

        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: KinematicsResult
        '''
        # 限制线速度
        linear = max(-self.max_linear_speed,
                     min(self.max_linear_speed, linear_speed))

        # 计算转向角（阿克曼几何）
        steering_angle = self._calc_steering_angle(linear, angular_speed)

        # 差速计算：内外轮速不同以匹配转弯几何
        left_speed = (linear - angular_speed * self.track_width / 2.0) * self.motor_speed_factor
        right_speed = (linear + angular_speed * self.track_width / 2.0) * self.motor_speed_factor

        motor_speeds = [
            (self.left_rear_motor_id, left_speed),
            (self.right_rear_motor_id, right_speed),
        ]

        # 计算舵机位置
        servo_value = self._calc_servo_value(steering_angle)
        servo_positions = [
            (self.steering_servo_id, servo_value),
        ]

        return KinematicsResult(
            motor_speeds=motor_speeds,
            servo_positions=servo_positions,
        )

    def compute_odometry(
        self, motor_speeds: List[float], dt: float
    ) -> Tuple[float, float, float]:
        '''
        :brief 里程计计算
        :desc
            根据电机速度反馈和时间步长计算位姿增量。
            采用简单的航迹推算 (dead reckoning)：
                vx = 平均轮速 × π × wheel_diameter (转换为线速度)
                dx = vx × dt × cos(yaw)
                dy = vx × dt × sin(yaw)
                dyaw = ω × dt
            其中 ω 由阿克曼逆运动学从转向角推算。

            参考: bak/src/driver/controller/controller/odom_publisher_node.py

        :param motor_speeds: [左后轮速, 右后轮速]，单位: rps (转/秒)
        :param dt: 时间步长 (秒)
        :return: (dx, dy, dyaw) 位姿增量 (m, m, rad)
        :attention 返回的是增量而非绝对位姿，累积由调用者负责
        '''
        if len(motor_speeds) < 2 or dt <= 0:
            return (0.0, 0.0, 0.0)

        # 平均电机速度 → 线速度
        avg_speed = (motor_speeds[0] + motor_speeds[1]) / 2.0
        vx = avg_speed * math.pi * self.wheel_diameter

        # 差速 → 角速度（通过轮距估算）
        speed_diff = motor_speeds[1] - motor_speeds[0]
        omega = (speed_diff * math.pi * self.wheel_diameter) / self.track_width

        # 位姿增量（在机器人本体坐标系下）
        dx = vx * dt
        dy = 0.0  # 阿克曼底盘无侧向运动
        dyaw = omega * dt

        return (dx, dy, dyaw)

    def get_motor_count(self) -> int:
        '''
        :brief 阿克曼底盘电机数量
        :return: 2（左后 + 右后驱动电机）
        '''
        return 2

    def get_servo_count(self) -> int:
        '''
        :brief 阿克曼底盘舵机数量
        :return: 1（前桥转向舵机）
        '''
        return 1

    # ============ 内部计算方法 ============

    def _calc_steering_angle(self, linear_speed: float, angular_speed: float) -> float:
        '''
        :brief 计算转向角
        :desc 阿克曼几何: tan(δ) = L × ω / v
        :param linear_speed: 线速度 (m/s)
        :param angular_speed: 角速度 (rad/s)
        :return: 转向角 (度)
        '''
        if abs(linear_speed) < 0.01:
            return 0.0

        try:
            ratio = (self.wheelbase * angular_speed) / linear_speed
            steering_rad = math.atan(ratio)
            steering_deg = math.degrees(steering_rad)

            # 限制范围
            steering_deg = max(-self.max_steering_angle,
                               min(self.max_steering_angle, steering_deg))

            return steering_deg * self.steering_direction

        except (ValueError, ZeroDivisionError):
            return 0.0

    def _calc_servo_value(self, steering_angle: float) -> int:
        '''
        :brief 计算舵机 PWM 值
        :param steering_angle: 转向角 (度)
        :return: 舵机 PWM 脉宽值 (μs)
        '''
        if self.max_steering_angle == 0:
            return self.servo_neutral

        # 归一化到 [-1, 1]
        normalized = steering_angle / self.max_steering_angle
        normalized = max(-1.0, min(1.0, normalized))

        # 转换为舵机值
        servo_value = self.servo_neutral + int(normalized * self.servo_range)

        return servo_value

    def _speed_to_rps(self, linear_speed: float) -> float:
        '''
        :brief 线速度转换为电机转速 (rps)
        :param linear_speed: 线速度 (m/s)
        :return: 电机转速 (转/秒)
        '''
        if self.wheel_diameter <= 0:
            return 0.0
        return linear_speed / (math.pi * self.wheel_diameter)
