"""
:brief 定位融合公共事件
:desc 发布融合后的机器人位姿和定位质量，供导航、遥测、Monitor 和后端桥接使用。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增定位融合位姿和质量事件
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class LocalizationPoseEvent(Event):
    """融合定位位姿事件"""

    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0
    linear_speed: float = 0.0
    angular_speed: float = 0.0
    confidence: float = 0.0
    valid: bool = False
    map_id: str = ""
    quality_status: str = "unavailable"
    source_mode: str = "real"
    scan_match_confidence: float = 0.0
    pose_source: str = "odom"


@dataclass
class LocalizationQualityEvent(Event):
    """定位质量事件"""

    confidence: float = 0.0
    valid: bool = False
    quality_status: str = "unavailable"
    reason: str = ""
    map_id: str = ""
    source_mode: str = "real"
