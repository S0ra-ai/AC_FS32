'''
:brief 导航模块私有事件定义
:desc 定义导航模块内部使用的控制事件

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class NavigationCancelEvent(Event):
    '''取消当前导航任务'''
    reason: str = ""  # 取消原因


@dataclass
class WaypointReachedEvent(Event):
    '''到达路径中的一个航点'''
    waypoint_index: int = 0    # 当前航点索引
    total_waypoints: int = 0   # 航点总数
    x: float = 0.0             # 航点世界 X (m)
    y: float = 0.0             # 航点世界 Y (m)
