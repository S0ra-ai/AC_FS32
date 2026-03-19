'''
:brief 运动学策略模块
:desc
    提供底盘运动学的策略模式实现。
    通过 KinematicsBase 抽象基类定义统一接口，
    各平台（阿克曼小车、四足机器人）实现具体的运动学算法。

    支持的运动学类型:
    - AckermannKinematics: 阿克曼转向底盘（PLATFORM_CAR）
    - QuadrupedKinematics: 四足机器人（PLATFORM_DOG）

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 四足运动学完整实现，新增 PuppyMotionEngine 和 ActionGroupPlayer
    1.0.0 - 2026/03/18
        :brief 初始版本，实现阿克曼运动学，四足占位
'''
from .base import KinematicsBase, KinematicsResult
from .ackermann import AckermannKinematics
from .quadruped import QuadrupedKinematics
from .puppy_engine import PuppyMotionEngine
from .action_player import ActionGroupPlayer

__all__ = [
    'KinematicsBase',
    'KinematicsResult',
    'AckermannKinematics',
    'QuadrupedKinematics',
    'PuppyMotionEngine',
    'ActionGroupPlayer',
]
