'''
:brief 色块追踪算法
:desc LAB 色彩空间分割 + PID 控制追踪器，从 bak/ ROS2 代码迁移重构

:author Hiwonder, AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本，从 ROS2 迁移到事件驱动架构
'''
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import cv2
except ImportError:
    cv2 = None
try:
    import numpy as np
except ImportError:
    np = None

from sub.perception_fusion.pid import PID


# 默认颜色预设 (LAB 色彩空间范围)
COLOR_PRESETS: dict[str, dict[str, list[int]]] = {
    "red":    {"L": [0, 255], "A": [128, 255], "B": [128, 255]},
    "green":  {"L": [0, 255], "A": [0, 128],   "B": [128, 255]},
    "blue":   {"L": [0, 255], "A": [0, 128],   "B": [0, 128]},
    "yellow": {"L": [100, 255], "A": [0, 150],  "B": [150, 255]},
}


@dataclass
class TrackerResult:
    '''
    :brief 色块追踪单帧结果
    '''
    found: bool = False
    x: float = 0.0       # 目标中心 X (处理分辨率像素坐标)
    y: float = 0.0       # 目标中心 Y (处理分辨率像素坐标)
    radius: float = 0.0  # 最小外接圆半径 (像素)
    area: float = 0.0    # 轮廓面积 (像素²)


class ColorTracker:
    '''
    :brief LAB 色彩空间色块追踪器
    :desc 对输入帧进行 LAB 分割、形态学处理、轮廓检测，
          跟踪最大色块并输出 PID 控制量
    '''

    # 默认配置
    DEFAULT_CONFIG: dict = {
        "processing_size": [320, 240],
        "min_contour_area": 40,
        "lost_threshold": 5,
        "track_distance_max": 100,
        "deadband": 20,
        "x_center": 160,
        "y_stop": 180,
        "pid_dist": {"kp": 0.002, "ki": 0.0, "kd": 0.0},
        "pid_yaw":  {"kp": 0.006, "ki": 0.0, "kd": 0.0},
        "linear_speed_range": [-0.35, 0.35],
        "angular_speed_range": [-2.0, 2.0],
    }

    def __init__(self, config: Optional[dict] = None):
        '''
        :brief 初始化色块追踪器
        :param config: 配置字典，缺失键使用 DEFAULT_CONFIG 补全
        '''
        cfg = dict(self.DEFAULT_CONFIG)
        if config:
            cfg.update(config)

        self._proc_w: int = int(cfg["processing_size"][0])
        self._proc_h: int = int(cfg["processing_size"][1])
        self._min_area: int = int(cfg["min_contour_area"])
        self._lost_threshold: int = int(cfg["lost_threshold"])
        self._track_dist_max: float = float(cfg["track_distance_max"])
        self._deadband: int = int(cfg["deadband"])
        self._x_center: int = int(cfg["x_center"])
        self._y_stop: int = int(cfg["y_stop"])

        pid_d = cfg["pid_dist"]
        lin_range = cfg["linear_speed_range"]
        self._pid_dist = PID(
            pid_d["kp"], pid_d["ki"], pid_d["kd"],
            output_min=lin_range[0], output_max=lin_range[1],
        )

        pid_y = cfg["pid_yaw"]
        ang_range = cfg["angular_speed_range"]
        self._pid_yaw = PID(
            pid_y["kp"], pid_y["ki"], pid_y["kd"],
            output_min=ang_range[0], output_max=ang_range[1],
        )

        # 目标颜色 LAB 范围
        self._lab_min: Optional[np.ndarray] = None
        self._lab_max: Optional[np.ndarray] = None

        # 帧间跟踪状态
        self._last_circle: Optional[tuple[tuple[float, float], float]] = None
        self._lost_count: int = 0

    # ----------------------------------------------------------
    # 公共接口
    # ----------------------------------------------------------

    def set_target_color(self, color_name: str, lab_range: Optional[dict] = None) -> None:
        '''
        :brief 设置目标颜色
        :param color_name: 颜色名称（用于查预设表）
        :param lab_range: LAB 阈值范围 {"L": [lo, hi], "A": [lo, hi], "B": [lo, hi]}，
                          为 None 时从 COLOR_PRESETS 查找
        '''
        if lab_range is None:
            lab_range = COLOR_PRESETS.get(color_name)
            if lab_range is None:
                logger.warning(f"[ColorTracker] 未知颜色 '{color_name}'，请提供 lab_range 参数")
                return None

        self._lab_min = np.array(
            [lab_range["L"][0], lab_range["A"][0], lab_range["B"][0]], dtype=np.uint8
        )
        self._lab_max = np.array(
            [lab_range["L"][1], lab_range["A"][1], lab_range["B"][1]], dtype=np.uint8
        )
        self.reset()

    def process_frame(self, frame: np.ndarray) -> TrackerResult:
        '''
        :brief 处理单帧图像，检测并跟踪色块
        :param frame: BGR 格式输入帧
        :return TrackerResult 追踪结果
        '''
        if self._lab_min is None or self._lab_max is None:
            return TrackerResult()

        # 预处理
        resized = cv2.resize(frame, (self._proc_w, self._proc_h))
        lab = cv2.cvtColor(resized, cv2.COLOR_BGR2LAB)
        blurred = cv2.GaussianBlur(lab, (5, 5), 5)

        # 颜色分割
        mask = cv2.inRange(blurred, self._lab_min, self._lab_max)

        # 形态学处理
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        mask = cv2.erode(mask, kernel, iterations=2)
        mask = cv2.dilate(mask, kernel, iterations=2)

        # 轮廓检测
        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[-2]
        contour_area = [
            (c, math.fabs(cv2.contourArea(c)))
            for c in contours
        ]
        contour_area = [(c, a) for c, a in contour_area if a > self._min_area]

        circle = self._match_circle(contour_area)

        if circle is not None:
            (cx, cy), cr = circle
            self._last_circle = circle
            self._lost_count = 0
            area = max((a for _, a in contour_area), default=0.0)
            return TrackerResult(found=True, x=cx, y=cy, radius=cr, area=area)

        # 未找到目标
        self._lost_count += 1
        if self._lost_count >= self._lost_threshold:
            self._last_circle = None
        return TrackerResult()

    def compute_control(self, result: TrackerResult) -> tuple[float, float]:
        '''
        :brief 根据追踪结果计算 PID 控制输出
        :param result: process_frame 返回的追踪结果
        :return (linear_speed, angular_speed)
        '''
        if not result.found:
            return 0.0, 0.0

        linear_speed = 0.0
        angular_speed = 0.0

        # 距离 PID (Y 轴)
        y_error = result.y - self._y_stop
        if abs(y_error) > self._deadband:
            linear_speed = self._pid_dist.compute(y_error)
        else:
            self._pid_dist.reset()

        # 偏航 PID (X 轴)
        x_error = result.x - self._x_center
        if abs(x_error) > self._deadband:
            angular_speed = self._pid_yaw.compute(x_error)
        else:
            self._pid_yaw.reset()

        return linear_speed, angular_speed

    def reset(self) -> None:
        '''
        :brief 重置追踪器状态
        '''
        self._last_circle = None
        self._lost_count = 0
        self._pid_dist.reset()
        self._pid_yaw.reset()

    @property
    def is_lost(self) -> bool:
        '''
        :brief 目标是否已丢失
        '''
        return self._lost_count >= self._lost_threshold

    @property
    def lost_count(self) -> int:
        '''
        :brief 连续丢失帧数
        '''
        return self._lost_count

    # ----------------------------------------------------------
    # 内部方法
    # ----------------------------------------------------------

    def _match_circle(
        self, contour_area: list[tuple[np.ndarray, float]]
    ) -> Optional[tuple[tuple[float, float], float]]:
        '''
        :brief 从候选轮廓中匹配最佳圆形目标
        :desc 如果有历史跟踪位置，选择距离最近的；否则选择面积最大的
        :param contour_area: [(contour, area), ...] 已过滤的轮廓列表
        :return ((cx, cy), radius) 或 None
        '''
        if not contour_area:
            return None

        if self._last_circle is None:
            # 首次检测：选最大面积
            contour, _ = max(contour_area, key=lambda ca: ca[1])
            return cv2.minEnclosingCircle(contour)

        # 帧间跟踪：选最近的
        (last_x, last_y), _ = self._last_circle
        best_circle = None
        best_dist = float('inf')

        for contour, _ in contour_area:
            circle = cv2.minEnclosingCircle(contour)
            (cx, cy), _ = circle
            dist = math.sqrt((cx - last_x) ** 2 + (cy - last_y) ** 2)
            if dist < best_dist:
                best_dist = dist
                best_circle = circle

        if best_dist < self._track_dist_max:
            return best_circle
        return None
