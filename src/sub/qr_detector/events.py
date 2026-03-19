'''
:brief QR 码检测事件定义
:desc 定义 QR 码检测模块的所有事件类

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple
from core.EventBus import Event


@dataclass
class QRDetectionStartEvent(Event):
    '''QR 码检测启动事件'''
    pass


@dataclass
class QRDetectionStopEvent(Event):
    '''QR 码检测停止事件'''
    pass


@dataclass
class QRCodeDetectedEvent(Event):
    '''QR 码检测到事件'''
    qr_data: str = ""                                              # 解码内容
    center_x: float = 0.0                                          # 中心 X (归一化 0-1)
    center_y: float = 0.0                                          # 中心 Y (归一化 0-1)
    polygon_points: List[Tuple[float, float]] = field(default_factory=list)  # 顶点坐标 (归一化)
    frame_id: int = 0                                              # 帧序号
