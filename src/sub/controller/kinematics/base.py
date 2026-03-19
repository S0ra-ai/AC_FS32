'''
:brief 运动学策略基类
:desc
    定义运动学计算的抽象接口，所有平台（小车、小狗等）的运动学实现
    都必须继承此基类。通过策略模式实现底盘控制器与运动学算法的解耦。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，定义运动学策略抽象接口
'''
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Tuple

logger = logging.getLogger(__name__)


@dataclass
class KinematicsResult:
    '''
    :brief 运动学计算结果
    :desc
        封装运动学正解的输出，包含电机速度和舵机位置指令。
        由 KinematicsBase.compute() 返回，供底盘控制器发送至硬件。
    '''
    motor_speeds: List[Tuple[int, float]] = field(default_factory=list)
    '''电机速度列表 [(motor_id, speed), ...]，speed 单位取决于具体实现'''

    servo_positions: List[Tuple[int, int]] = field(default_factory=list)
    '''舵机位置列表 [(servo_id, position_us), ...]，position 单位：微秒(μs)'''


class KinematicsBase(ABC):
    '''
    :brief 运动学策略抽象基类
    :desc
        定义运动学计算的统一接口。各平台（阿克曼小车、四足机器人等）
        继承此类实现具体的正逆运动学算法。

    :attention
        - 子类必须实现所有抽象方法
        - compute() 返回 KinematicsResult，不直接操作硬件
        - config 字典来自 ConfigManager 加载的 controller.json
    '''

    def __init__(self, config: dict) -> None:
        '''
        :brief 初始化运动学策略
        :param config: 底盘配置字典（来自 controller.json）
        '''
        self._config = config
        self._load_params(config)

    def _load_params(self, config: dict) -> None:
        '''
        :brief 从配置字典加载参数（子类可覆盖）
        :param config: 底盘配置字典
        '''
        pass

    @abstractmethod
    def compute(self, linear_speed: float, angular_speed: float) -> KinematicsResult:
        '''
        :brief 运动学正解：将 (线速度, 角速度) 转换为电机/舵机指令
        :param linear_speed: 线速度 (m/s)，正数前进，负数后退
        :param angular_speed: 角速度 (rad/s)，正数右转，负数左转
        :return: KinematicsResult 包含电机速度和舵机位置
        '''
        ...

    @abstractmethod
    def compute_odometry(
        self, motor_speeds: List[float], dt: float
    ) -> Tuple[float, float, float]:
        '''
        :brief 里程计计算：根据电机反馈计算位姿增量
        :param motor_speeds: 各电机当前速度列表
        :param dt: 时间步长 (秒)
        :return: (dx, dy, dyaw) 位姿增量，单位 (m, m, rad)
        '''
        ...

    @abstractmethod
    def get_motor_count(self) -> int:
        '''
        :brief 获取该平台的电机数量
        :return: 电机数量
        '''
        ...

    @abstractmethod
    def get_servo_count(self) -> int:
        '''
        :brief 获取该平台的舵机数量
        :return: 舵机数量
        '''
        ...

    def get_config(self) -> dict:
        '''
        :brief 获取当前配置
        :return: 配置字典
        '''
        return self._config

    def update_config(self, config: dict) -> None:
        '''
        :brief 更新配置（热重载时调用）
        :param config: 新的配置字典
        '''
        self._config = config
        self._load_params(config)
        logger.info(f"{self.__class__.__name__} 配置已更新")
