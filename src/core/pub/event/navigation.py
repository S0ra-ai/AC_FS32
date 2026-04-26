'''
:brief 导航相关公共事件
:desc 定义 LiDAR 扫描、障碍物检测、导航目标、地图更新等事件

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2025/07/15
        :brief 新增 LidarModeChangeEvent（LiDAR 行为模式切换事件）
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List
from core.EventBus import Event


@dataclass
class LidarScanEvent(Event):
    '''LiDAR 扫描数据事件'''
    scan_points: Optional[List] = None  # List of (angle, distance, quality)
    scan_time: float = 0.0

    def __post_init__(self):
        if self.scan_points is None:
            self.scan_points = []


@dataclass
class ObstacleDetectedEvent(Event):
    '''障碍物检测事件'''
    distance: float = 0.0      # 最近障碍物距离 (m)
    angle: float = 0.0         # 障碍物方位角 (deg)
    obstacle_count: int = 0


@dataclass
class ObstacleClearedEvent(Event):
    '''障碍物清除事件'''
    pass


@dataclass
class GoalPoseEvent(Event):
    '''导航目标位姿事件'''
    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0


@dataclass
class NavigationStatusEvent(Event):
    '''导航状态事件'''
    status: str = "IDLE"       # IDLE | NAVIGATING | REACHED | FAILED
    distance_remaining: float = 0.0
    progress: float = 0.0
    recovery_attempts: int = 0
    reason: str = ""


@dataclass
class MapUpdateEvent(Event):
    '''地图更新事件'''
    map_id: str = ""
    resolution: float = 0.05   # 栅格分辨率 (m/cell)
    width: int = 0
    height: int = 0


@dataclass
class LidarModeChangeEvent(Event):
    '''LiDAR 行为模式切换事件'''
    mode: int = 0              # 0=关闭, 1=避障, 2=跟随, 3=守卫
    threshold: float = 0.6     # 距离阈值 (m)
    scan_angle: int = 90       # 扫描角度范围 (度)
    speed: float = 0.2         # 基础速度 (m/s)
