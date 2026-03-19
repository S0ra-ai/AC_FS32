'''
:brief 跌倒检测事件定义

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class FallDetectionStartEvent(Event):
    '''跌倒检测启动事件'''
    pass


@dataclass
class FallDetectionStopEvent(Event):
    '''跌倒检测停止事件'''
    pass


@dataclass
class FallDetectedEvent(Event):
    '''跌倒检测到事件'''
    avg_y: float = 0.0           # 关键点平均Y坐标 (归一化 0-1)
    confidence: float = 0.0      # 平均关键点置信度


@dataclass
class FallRecoveredEvent(Event):
    '''跌倒恢复事件'''
    pass
