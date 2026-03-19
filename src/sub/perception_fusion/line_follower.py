'''
:brief 巡线算法
:desc 三级加权 ROI 巡线算法，从 bak/ ROS2 代码迁移重构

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
from dataclasses import dataclass, field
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
from sub.perception_fusion.color_tracker import COLOR_PRESETS


@dataclass
class ROIResult:
    '''
    :brief 单个 ROI 区域的检测结果
    '''
    found: bool = False
    center_x: float = 0.0  # 线中心 X (原图像素坐标)
    center_y: float = 0.0  # 线中心 Y (原图像素坐标)
    weight: float = 0.0    # 该 ROI 的权重


@dataclass
class LineResult:
    '''
    :brief 巡线单帧结果
    '''
    found: bool = False
    center_x: float = 0.0          # 加权质心 X (像素坐标)
    deflection_angle: float = 0.0  # 偏转角 (弧度)
    roi_results: list[ROIResult] = field(default_factory=list)


class LineFollower:
    '''
    :brief 三级加权 ROI 巡线器
    :desc 在图像的三个 ROI 区域分别检测线，
          按权重加权计算偏移，输出 PID 控制量
    '''

    # 默认配置
    DEFAULT_CONFIG: dict = {
        "rois": [
            {"y_start": 0.81, "y_end": 0.83, "x_start": 0.0, "x_end": 1.0, "weight": 0.7},
            {"y_start": 0.69, "y_end": 0.71, "x_start": 0.0, "x_end": 1.0, "weight": 0.2},
            {"y_start": 0.57, "y_end": 0.59, "x_start": 0.0, "x_end": 1.0, "weight": 0.1},
        ],
        "min_contour_area": 30,
        "lost_threshold": 5,
        "linear_speed": 0.15,
        "pid_angular": {"kp": 1.1, "ki": 0.001, "kd": 0.0},
        "angular_speed_range": [-2.0, 2.0],
    }

    def __init__(self, config: Optional[dict] = None):
        '''
        :brief 初始化巡线器
        :param config: 配置字典，缺失键使用 DEFAULT_CONFIG 补全
        '''
        cfg = dict(self.DEFAULT_CONFIG)
        if config:
            cfg.update(config)

        # ROI 配置：[(y_start, y_end, x_start, x_end, weight), ...]
        self._rois: list[tuple[float, float, float, float, float]] = []
        for roi in cfg["rois"]:
            self._rois.append((
                float(roi["y_start"]),
                float(roi["y_end"]),
                float(roi["x_start"]),
                float(roi["x_end"]),
                float(roi["weight"]),
            ))

        self._weight_sum: float = sum(r[4] for r in self._rois)
        self._min_area: int = int(cfg["min_contour_area"])
        self._lost_threshold: int = int(cfg["lost_threshold"])
        self._linear_speed: float = float(cfg["linear_speed"])

        pid_a = cfg["pid_angular"]
        ang_range = cfg["angular_speed_range"]
        self._pid_angular = PID(
            pid_a["kp"], pid_a["ki"], pid_a["kd"],
            output_min=ang_range[0], output_max=ang_range[1],
        )

        # 目标颜色 LAB 范围
        self._lab_min: Optional[np.ndarray] = None
        self._lab_max: Optional[np.ndarray] = None

        # 状态
        self._lost_count: int = 0

    # ----------------------------------------------------------
    # 公共接口
    # ----------------------------------------------------------

    def set_target_color(self, color_name: str, lab_range: Optional[dict] = None) -> None:
        '''
        :brief 设置线颜色
        :param color_name: 颜色名称（用于查预设表）
        :param lab_range: LAB 阈值范围 {"L": [lo, hi], "A": [lo, hi], "B": [lo, hi]}，
                          为 None 时从 COLOR_PRESETS 查找
        '''
        if lab_range is None:
            lab_range = COLOR_PRESETS.get(color_name)
            if lab_range is None:
                logger.warning(f"[LineFollower] 未知颜色 '{color_name}'，请提供 lab_range 参数")
                return None

        self._lab_min = np.array(
            [lab_range["L"][0], lab_range["A"][0], lab_range["B"][0]], dtype=np.uint8
        )
        self._lab_max = np.array(
            [lab_range["L"][1], lab_range["A"][1], lab_range["B"][1]], dtype=np.uint8
        )
        self.reset()

    def process_frame(self, frame: np.ndarray) -> LineResult:
        '''
        :brief 处理单帧图像，在三级 ROI 中检测线并加权计算偏转角
        :param frame: BGR 格式输入帧
        :return LineResult 巡线结果
        '''
        if self._lab_min is None or self._lab_max is None:
            return LineResult()

        h, w = frame.shape[:2]

        centroid_sum: float = 0.0
        weight_active: float = 0.0
        roi_results: list[ROIResult] = []

        for (y_start, y_end, x_start, x_end, weight) in self._rois:
            roi_result = self._process_roi(
                frame, h, w, y_start, y_end, x_start, x_end, weight
            )
            roi_results.append(roi_result)
            if roi_result.found:
                centroid_sum += roi_result.center_x * weight
                weight_active += weight

        if weight_active == 0.0:
            self._lost_count += 1
            if self._lost_count >= self._lost_threshold:
                self._pid_angular.reset()
            return LineResult(found=False, roi_results=roi_results)

        self._lost_count = 0
        center_pos = centroid_sum / self._weight_sum
        deflection_angle = -math.atan((center_pos - w / 2.0) / (h / 2.0))

        return LineResult(
            found=True,
            center_x=center_pos,
            deflection_angle=deflection_angle,
            roi_results=roi_results,
        )

    def compute_control(self, result: LineResult) -> tuple[float, float]:
        '''
        :brief 根据巡线结果计算控制输出
        :param result: process_frame 返回的巡线结果
        :return (linear_speed, angular_speed)
        '''
        if not result.found:
            return 0.0, 0.0

        angular_speed = self._pid_angular.compute(result.deflection_angle)
        return self._linear_speed, angular_speed

    def reset(self) -> None:
        '''
        :brief 重置巡线器状态
        '''
        self._lost_count = 0
        self._pid_angular.reset()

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

    def _process_roi(
        self,
        frame: np.ndarray,
        h: int,
        w: int,
        y_start: float,
        y_end: float,
        x_start: float,
        x_end: float,
        weight: float,
    ) -> ROIResult:
        '''
        :brief 处理单个 ROI 区域
        :param frame: BGR 格式原始帧
        :param h: 帧高度
        :param w: 帧宽度
        :param y_start: ROI 纵向起始比例
        :param y_end: ROI 纵向结束比例
        :param x_start: ROI 横向起始比例
        :param x_end: ROI 横向结束比例
        :param weight: 该 ROI 的权重
        :return ROIResult
        '''
        y1 = int(y_start * h)
        y2 = int(y_end * h)
        x1 = int(x_start * w)
        x2 = int(x_end * w)

        blob = frame[y1:y2, x1:x2]
        if blob.size == 0:
            return ROIResult(weight=weight)

        lab = cv2.cvtColor(blob, cv2.COLOR_BGR2LAB)
        blurred = cv2.GaussianBlur(lab, (3, 3), 3)
        mask = cv2.inRange(blurred, self._lab_min, self._lab_max)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        mask = cv2.erode(mask, kernel)
        mask = cv2.dilate(mask, kernel)

        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_TC89_L1)[-2]

        max_ca = self._get_area_max_contour(contours, self._min_area)
        if max_ca is None:
            return ROIResult(weight=weight)

        contour, _ = max_ca
        rect = cv2.minAreaRect(contour)
        box = np.intp(cv2.boxPoints(rect))

        # 对角点取中心
        pt1_x, pt1_y = box[0, 0], box[0, 1]
        pt3_x, pt3_y = box[2, 0], box[2, 1]
        line_center_x = (pt1_x + pt3_x) / 2.0 + x1  # 转换到原图坐标
        line_center_y = (pt1_y + pt3_y) / 2.0 + y1

        return ROIResult(
            found=True,
            center_x=line_center_x,
            center_y=line_center_y,
            weight=weight,
        )

    @staticmethod
    def _get_area_max_contour(
        contours: list, threshold: int = 30
    ) -> Optional[tuple[np.ndarray, float]]:
        '''
        :brief 获取面积最大的轮廓
        :param contours: 轮廓列表
        :param threshold: 最小面积阈值
        :return (contour, area) 或 None
        '''
        contour_area = [
            (c, math.fabs(cv2.contourArea(c)))
            for c in contours
        ]
        contour_area = [(c, a) for c, a in contour_area if a > threshold]
        if contour_area:
            return max(contour_area, key=lambda ca: ca[1])
        return None
