'''
:brief 手势方向分类器
:desc 基于 cv2.fitLine 的手势运动方向分类，从 bak/ ROS2 代码迁移重构

:author Hiwonder, AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本，从 ROS2 迁移到事件驱动架构
'''
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Optional

try:
    import cv2
except ImportError:
    cv2 = None
try:
    import numpy as np
except ImportError:
    np = None

DEFAULT_CONFIG = {
    "min_points": 5,            # 最少分类点数
    "max_points": 30,           # 轨迹缓冲区上限
    "horizontal_threshold": 30, # 水平判定阈值 (度)
    "vertical_threshold": 60,   # 垂直判定阈值 (度)
}


@dataclass
class GestureResult:
    '''手势分类结果'''
    gesture: str = "none"       # "left" | "right" | "forward" | "backward" | "none"
    confidence: float = 0.0     # 0.0 ~ 1.0
    angle: float = 0.0          # 拟合直线角度 (度)


class GestureClassifier:
    '''
    :brief 手势运动方向分类器
    :desc 积累手部轨迹点，通过 cv2.fitLine 拟合方向并分类。
          纯计算类，无副作用。
    '''

    def __init__(self, config: Optional[dict] = None):
        '''
        :brief 初始化手势分类器
        :param config: 配置字典，缺省使用 DEFAULT_CONFIG
        '''
        cfg = {**DEFAULT_CONFIG, **(config or {})}

        self._min_points: int = cfg["min_points"]
        self._max_points: int = cfg["max_points"]
        self._horizontal_threshold: float = cfg["horizontal_threshold"]
        self._vertical_threshold: float = cfg["vertical_threshold"]

        self._points: deque = deque(maxlen=self._max_points)
        self._left_right: list = []
        self._up_down: list = []
        self._last_point: Optional[tuple] = None

    def add_point(self, x: float, y: float) -> None:
        '''
        :brief 添加手部位置点到轨迹缓冲
        :param x: 手部 x 坐标（图像坐标系）
        :param y: 手部 y 坐标（图像坐标系）
        '''
        if self._last_point is not None:
            x_diff = x - self._last_point[0]
            y_diff = y - self._last_point[1]
            self._left_right.append(1 if x_diff > 0 else -1)
            self._up_down.append(1 if y_diff > 0 else -1)

        self._points.append((x, y))
        self._last_point = (x, y)

        # 同步裁剪方向列表（与 points 保持一致）
        max_deltas = self._max_points - 1
        if len(self._left_right) > max_deltas:
            self._left_right = self._left_right[-max_deltas:]
        if len(self._up_down) > max_deltas:
            self._up_down = self._up_down[-max_deltas:]

    def classify(self) -> GestureResult:
        '''
        :brief 分析累积轨迹并分类手势方向
        :return GestureResult 包含手势名称、置信度和拟合角度
        '''
        result = GestureResult()

        if len(self._points) < self._min_points:
            return result

        # 拟合直线
        pts = np.array(list(self._points), dtype=np.float32)
        line = cv2.fitLine(pts, cv2.DIST_L2, 0, 0.01, 0.01)
        vx = float(line[0][0])

        # 计算角度: arccos(|vx|) → degrees
        vx_clamped = max(-1.0, min(1.0, abs(vx)))
        angle = math.degrees(math.acos(vx_clamped))
        result.angle = angle

        # 角度分类
        h_thresh = self._horizontal_threshold
        v_thresh = self._vertical_threshold

        if 0 <= angle < h_thresh:
            # 水平手势
            lr_sum = sum(self._left_right) if self._left_right else 0
            result.gesture = "right" if lr_sum > 0 else "left"
        elif v_thresh < angle <= 90:
            # 垂直手势（图像坐标系: y 向下为正 → 对应前进）
            ud_sum = sum(self._up_down) if self._up_down else 0
            result.gesture = "forward" if ud_sum > 0 else "backward"
        else:
            # 死区 [h_thresh, v_thresh]
            result.gesture = "none"

        result.confidence = self._calc_confidence(angle, len(self._points))
        return result

    def reset(self) -> None:
        '''
        :brief 清空轨迹缓冲
        '''
        self._points.clear()
        self._left_right.clear()
        self._up_down.clear()
        self._last_point = None

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _calc_confidence(self, angle: float, point_count: int) -> float:
        '''
        :brief 计算分类置信度
        :desc 综合考虑点数量和角度与死区中心的距离
        :param angle: 拟合角度 (度)
        :param point_count: 轨迹点数量
        :return 0.0 ~ 1.0 的置信度
        '''
        h_thresh = self._horizontal_threshold
        v_thresh = self._vertical_threshold
        deadband_center = (h_thresh + v_thresh) / 2.0
        deadband_half = (v_thresh - h_thresh) / 2.0

        # 角度清晰度：离死区越远越高
        if deadband_half > 0:
            dist_from_center = abs(angle - deadband_center)
            angle_clarity = min(dist_from_center / deadband_half, 1.0)
        else:
            angle_clarity = 1.0

        # 点数充足度
        point_ratio = min(point_count / self._max_points, 1.0)

        # 加权组合
        confidence = 0.6 * angle_clarity + 0.4 * point_ratio
        return round(max(0.0, min(1.0, confidence)), 3)
