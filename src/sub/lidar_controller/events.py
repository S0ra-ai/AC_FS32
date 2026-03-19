'''
:brief LiDAR 控制器事件定义
:desc
    定义 LiDAR 控制器子模块的模块私有事件，
    包括模式切换事件和状态上报事件。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class LidarModeChangeEvent(Event):
    '''LiDAR 工作模式切换事件'''
    mode: int = 0  # 0=禁用, 1=避障, 2=跟随, 3=巡逻


@dataclass
class LidarStatusEvent(Event):
    '''LiDAR 控制器状态上报事件'''
    mode: int = 0                  # 当前工作模式
    nearest_distance: float = 0.0  # 最近障碍物距离 (m)
    nearest_angle: float = 0.0     # 最近障碍物方位角 (度)
