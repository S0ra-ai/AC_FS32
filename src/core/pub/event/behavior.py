"""
:brief 行为控制公共事件
:desc 定义人员跟随、巡逻等高级行为的启停事件

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class FollowStartEvent(Event):
    """开始人员跟随事件"""

    target_type: str = "person"
    follow_distance: float = 1.0


@dataclass
class FollowStopEvent(Event):
    """停止人员跟随事件"""

    reason: str = ""


@dataclass
class FollowStatusEvent(Event):
    """跟随状态更新事件"""

    state: str = "idle"
    target_distance: float = 0.0
    target_angle: float = 0.0
    target_found: bool = False
