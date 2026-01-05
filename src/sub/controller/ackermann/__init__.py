'''
:brief 阿克曼底盘控制包
:desc 提供阿克曼转向底盘的配置、运动学计算和控制接口

:author yy
:date 2026/01/05
:version 0.1.0
'''
from .config import AckermannConfig
from .kinematics import AckermannKinematics
from .controller import AckermannChassisController

__all__ = [
    'AckermannConfig',
    'AckermannKinematics',
    'AckermannChassisController',
]
