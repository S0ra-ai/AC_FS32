'''
:brief 巡线模块事件定义
:desc 巡线模块内部使用的事件（公共事件在 core.pub.event.vision 中定义）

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
class LineFollowingStartEvent(Event):
    '''巡线启动事件'''
    target_color: str = "black"


@dataclass
class LineFollowingStopEvent(Event):
    '''巡线停止事件'''
    pass
