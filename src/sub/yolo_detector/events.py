'''
:brief YOLO 检测模块事件定义
:desc YOLO 模块内部使用的事件（公共事件 DetectionResultEvent 在 core.pub.event.vision 中定义）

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
class YoloStartEvent(Event):
    '''YOLO 检测启动事件'''
    pass


@dataclass
class YoloStopEvent(Event):
    '''YOLO 检测停止事件'''
    pass
