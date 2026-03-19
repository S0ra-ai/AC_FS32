'''
:brief 感知融合事件定义
:desc 定义融合感知对象、融合场景更新等事件，用于模块间传递融合后的感知信息

:author Hiwonder
:date 2025/01/15
:version 2.0.0
:history
    2.0.0 - 2025/01/15
        :brief 重构事件定义，新增 FusedObjectEvent 和 FusedSceneEvent
    1.0.0 - 2026/01/10
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Dict, Any
from core.EventBus import Event


@dataclass
class FusedObjectEvent(Event):
    '''融合感知对象事件'''
    object_id: str = ""
    object_type: str = ""      # "obstacle", "person", "object"
    x: float = 0.0             # 世界坐标 x (m)
    y: float = 0.0             # 世界坐标 y (m)
    vx: float = 0.0            # 速度 x (m/s)
    vy: float = 0.0            # 速度 y (m/s)
    confidence: float = 0.0
    source: str = ""           # "lidar", "vision", "fused"


@dataclass
class FusedSceneEvent(Event):
    '''融合场景更新事件 - 周期性发布所有已知对象'''
    objects: List[Dict[str, Any]] = field(default_factory=list)
    timestamp: float = 0.0


@dataclass
class ObstacleLayerUpdatedEvent(Event):
    '''避障层更新事件'''
    obstacle_layer: Dict[str, Any] = field(default_factory=dict)
    layer_id: str = ""
