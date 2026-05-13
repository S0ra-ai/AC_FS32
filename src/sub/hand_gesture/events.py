"""
:brief 手势识别模块事件定义
:desc 手势模块内部事件（公共事件 GestureDetectedEvent 在 core.pub.event.vision 中定义）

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
class GestureStartEvent(Event):
    """手势识别启动事件"""

    pass


@dataclass
class GestureStopEvent(Event):
    """手势识别停止事件"""

    pass


@dataclass
class GestureActionEvent(Event):
    """手势映射动作事件"""

    gesture_name: str = ""
    action: str = ""
