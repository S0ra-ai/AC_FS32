'''
:brief 导航模块私有事件定义
:desc 定义导航模块内部使用的控制事件

:author Hiwonder
:date 2025/01/15
:version 1.1.0
:history
    1.1.0 - 2026/03/19
        :brief 新增巡逻事件 PatrolStartEvent/PatrolStopEvent
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple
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


@dataclass
class PatrolStartEvent(Event):
    '''启动巡逻模式'''
    waypoints: List[Tuple[float, float]] = field(default_factory=list)
    loop: bool = True          # 是否循环巡逻
    speed: float = 0.2         # 巡逻速度 (m/s)


@dataclass
class PatrolStopEvent(Event):
    '''停止巡逻模式'''
    reason: str = "user_command"
