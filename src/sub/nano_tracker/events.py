"""
:brief 目标追踪模块事件

:author AI
:date 2026/03/19
:version 1.0.0
"""

from dataclasses import dataclass
from typing import Optional, Tuple
from core.EventBus import Event


@dataclass
class NanoTrackStartEvent(Event):
    """启动 NanoTrack 追踪事件"""

    bbox: Optional[Tuple[int, int, int, int]] = None  # (x, y, w, h) 初始目标框
    auto_follow: bool = False  # 是否自动跟随


@dataclass
class NanoTrackStopEvent(Event):
    """停止 NanoTrack 追踪事件"""

    pass
