"""
:brief 运动学策略模块
:desc
    提供底盘运动学的策略模式实现。
    通过 KinematicsBase 抽象基类定义统一接口，
    小车平台实现具体的阿克曼运动学算法。

    支持的运动学类型:
    - AckermannKinematics: 阿克曼转向底盘（PLATFORM_CAR）

:author AI
:date 2026/03/18
:version 1.2.0
:history
    1.2.0 - 2026/03/23
        :brief 活跃代码收敛为小车运动学，四足实现迁入 bak
    1.1.0 - 2026/03/18
        :brief 历史版本曾包含四足运动学实现（现已迁入 bak）
    1.0.0 - 2026/03/18
        :brief 初始版本，实现阿克曼运动学，四足占位
"""

from .base import KinematicsBase, KinematicsResult
from .ackermann import AckermannKinematics

__all__ = [
    "KinematicsBase",
    "KinematicsResult",
    "AckermannKinematics",
]
