'''
:brief 视觉相关公共事件
:desc 定义目标追踪、检测、手势识别等视觉处理事件

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List
from core.EventBus import Event


@dataclass
class TrackingStartEvent(Event):
    '''目标追踪启动事件'''
    target_type: str = "color"  # "color" | "object" | "line"
    target_value: str = ""      # 目标值（如颜色名、类别名）


@dataclass
class TrackingResultEvent(Event):
    '''追踪结果事件'''
    target_type: str = "color"
    x: float = 0.0             # 目标在图像中的X坐标（归一化0-1）
    y: float = 0.0             # 目标在图像中的Y坐标（归一化0-1）
    width: float = 0.0         # 目标宽度（归一化）
    height: float = 0.0        # 目标高度（归一化）
    confidence: float = 0.0    # 置信度
    found: bool = False        # 是否找到目标


@dataclass
class TrackingLostEvent(Event):
    '''追踪丢失事件'''
    target_type: str = "color"
    reason: str = ""


@dataclass
class TrackingStopEvent(Event):
    '''追踪停止事件'''
    target_type: str = "color"


@dataclass
class DetectionResultEvent(Event):
    '''目标检测结果事件（YOLO等）'''
    detections: Optional[List] = None  # List of detection dicts
    frame_id: int = 0

    def __post_init__(self):
        if self.detections is None:
            self.detections = []


@dataclass
class GestureDetectedEvent(Event):
    '''手势检测事件'''
    gesture_name: str = ""
    confidence: float = 0.0
    hand_landmarks: Optional[List] = None

    def __post_init__(self):
        if self.hand_landmarks is None:
            self.hand_landmarks = []
