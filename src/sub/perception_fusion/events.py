'''
:brief 感知融合事件定义
:desc 定义激光雷达扫描、障碍物检测、环境地图更新、视觉帧和融合结果等事件

:author slt
:date 2026/01/10
:version 1.0.0
:history
    1.0.0 - 2026/01/10
        :brief 初始版本
'''

from dataclasses import dataclass, field
from typing import List, Dict, Any
import sys
import os

# 确保能导入核心模块
from pathlib import Path
SRC_PATH = Path(__file__).parent.parent.parent
sys.path.append(str(SRC_PATH))

from core.EventBus import Event

@dataclass
class LidarScanEvent(Event):
    '''
    :brief 激光雷达扫描事件
    :desc 包含激光雷达的原始扫描数据
    '''
    scan_data: Dict[str, Any] = field(default_factory=dict)  # 包含角度、距离等信息
    frame_id: str = ""  # 帧标识符


@dataclass
class ObstacleDetectedEvent(Event):
    '''
    :brief 障碍物检测事件
    :desc 包含检测到的障碍物信息
    '''
    obstacles: List[Dict[str, Any]] = field(default_factory=list)  # 障碍物列表，每个障碍物包含位置、大小、类型等
    frame_id: str = ""  # 帧标识符


@dataclass
class EnvironmentMapUpdatedEvent(Event):
    '''
    :brief 环境地图更新事件
    :desc 包含更新后的环境地图信息
    '''
    map_data: Dict[str, Any] = field(default_factory=dict)  # 地图数据
    map_id: str = ""  # 地图标识符


@dataclass
class VisionFrameEvent(Event):
    '''
    :brief 视觉帧事件
    :desc 包含视觉传感器的原始图像数据
    '''
    image_data: Any = None  # 图像数据
    frame_id: str = ""  # 帧标识符


@dataclass
class FusionResultEvent(Event):
    '''
    :brief 感知融合结果事件
    :desc 包含激光雷达和视觉融合后的障碍物信息
    '''
    fused_obstacles: List[Dict[str, Any]] = field(default_factory=list)  # 融合后的障碍物列表
    confidence: float = 0.0  # 融合结果置信度
    frame_id: str = ""  # 帧标识符


@dataclass
class ObstacleLayerUpdatedEvent(Event):
    '''
    :brief 避障层更新事件
    :desc 包含更新后的避障层信息
    '''
    obstacle_layer: Dict[str, Any] = field(default_factory=dict)  # 避障层数据
    layer_id: str = ""  # 避障层标识符
