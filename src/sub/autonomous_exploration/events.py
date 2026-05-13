"""
:brief 自主探索事件定义
:desc 定义前沿探索启动、停止和状态事件。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增自主探索生命周期事件
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class ExplorationStartEvent(Event):
    """启动自主探索"""

    max_radius_m: float = 4.0
    return_to_start: bool = True
    save_on_complete: bool = True
    map_name: str = ""


@dataclass
class ExplorationStopEvent(Event):
    """停止自主探索"""

    reason: str = "user_stop"


@dataclass
class ExplorationStatusEvent(Event):
    """自主探索状态"""

    status: str = "idle"
    target_x: float = 0.0
    target_y: float = 0.0
    frontier_count: int = 0
    radius_m: float = 0.0
    reason: str = ""
