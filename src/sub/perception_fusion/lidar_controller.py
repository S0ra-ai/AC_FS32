'''
:brief LiDAR 行为控制器
:desc 三模式 LiDAR 控制器（避障/跟随/守卫），从 bak/ ROS2 代码迁移重构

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
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

import numpy as np

from .pid import PID

# 模式常量
MODE_OFF = 0       # 关闭
MODE_AVOID = 1     # 避障模式
MODE_FOLLOW = 2    # 跟随模式
MODE_GUARD = 3     # 守卫模式

DEFAULT_CONFIG = {
    "threshold": 0.6,      # meters
    "scan_angle": 90,      # degrees (total, ±45° from forward)
    "speed": 0.2,          # m/s base speed
    "pid_distance": {"kp": 1.7, "ki": 0.0, "kd": 0.16},
    "pid_yaw": {"kp": 1.6, "ki": 0.0, "kd": 0.16},
}


@dataclass
class LidarResult:
    '''LiDAR 处理结果'''
    linear_speed: float = 0.0       # 期望前进速度 (m/s)
    angular_speed: float = 0.0      # 期望偏航角速度 (rad/s)
    nearest_distance: float = float('inf')  # 最近障碍物距离 (m)
    nearest_angle: float = 0.0      # 最近障碍物角度 (deg)
    mode: int = MODE_OFF            # 当前模式


class LidarController:
    '''
    :brief 多模式 LiDAR 行为控制器
    :desc 支持避障、跟随、守卫三种模式，纯计算无副作用。
          接收扫描点列表，输出速度指令。
    '''

    def __init__(self, config: Optional[dict] = None):
        '''
        :brief 初始化 LiDAR 控制器
        :param config: 配置字典，缺省使用 DEFAULT_CONFIG
        '''
        cfg = {**DEFAULT_CONFIG, **(config or {})}

        self._mode: int = MODE_OFF
        self._threshold: float = cfg["threshold"]
        self._scan_angle: float = cfg["scan_angle"]
        self._speed: float = cfg["speed"]
        self._last_act: int = 0

        pid_dist_cfg = cfg["pid_distance"]
        pid_yaw_cfg = cfg["pid_yaw"]

        self._pid_dist = PID(
            kp=pid_dist_cfg["kp"],
            ki=pid_dist_cfg["ki"],
            kd=pid_dist_cfg["kd"],
            output_min=-self._speed,
            output_max=self._speed,
        )
        self._pid_yaw = PID(
            kp=pid_yaw_cfg["kp"],
            ki=pid_yaw_cfg["ki"],
            kd=pid_yaw_cfg["kd"],
            output_min=-self._speed * 6.0,
            output_max=self._speed * 6.0,
        )

    # ------------------------------------------------------------------
    # 公共接口
    # ------------------------------------------------------------------

    @property
    def mode(self) -> int:
        return self._mode

    def set_mode(self, mode: int) -> None:
        '''
        :brief 切换运行模式
        :param mode: 0=关闭, 1=避障, 2=跟随, 3=守卫
        '''
        if not 0 <= mode <= 3:
            logger.error(f"[LidarController] Invalid mode {mode}, must be 0-3")
            return
        self._mode = mode
        self.reset()

    def process_scan(self, scan_points: list) -> LidarResult:
        '''
        :brief 处理一帧 LiDAR 扫描数据
        :param scan_points: [(angle_deg, distance_m, quality), ...] 原始扫描点
        :return LidarResult 包含速度指令和最近障碍物信息
        '''
        result = LidarResult(mode=self._mode)

        if self._mode == MODE_OFF or not scan_points:
            return result

        # 过滤并分区扫描数据
        half_angle = self._scan_angle / 2.0
        left_dists, right_dists, all_filtered = self._filter_scan(
            scan_points, half_angle
        )

        # 查找最近点
        nearest_dist, nearest_angle = self._find_nearest(all_filtered)
        result.nearest_distance = nearest_dist
        result.nearest_angle = nearest_angle

        if self._mode == MODE_AVOID:
            self._process_avoid(result, left_dists, right_dists)
        elif self._mode == MODE_FOLLOW:
            self._process_follow(result, nearest_dist, nearest_angle)
        elif self._mode == MODE_GUARD:
            self._process_guard(result, nearest_dist, nearest_angle)

        return result

    def reset(self) -> None:
        '''
        :brief 重置 PID 状态和内部变量
        '''
        self._pid_dist.reset()
        self._pid_yaw.reset()
        self._last_act = 0

    # ------------------------------------------------------------------
    # 扫描数据预处理
    # ------------------------------------------------------------------

    def _filter_scan(
        self, scan_points: list, half_angle: float
    ) -> Tuple[np.ndarray, np.ndarray, List[Tuple[float, float]]]:
        '''
        :brief 过滤扫描数据，按角度范围分为左右两侧
        :param scan_points: 原始扫描点列表
        :param half_angle: 半扫描角 (deg)
        :return (left_dists, right_dists, all_filtered)
                left_dists: 左侧有效距离数组
                right_dists: 右侧有效距离数组
                all_filtered: 所有有效 (angle, distance) 对
        '''
        left_dists: List[float] = []
        right_dists: List[float] = []
        all_filtered: List[Tuple[float, float]] = []

        for angle_deg, distance, quality in scan_points:
            # 归一化角度到 [-180, 180]
            a = self._normalize_angle(angle_deg)
            # 过滤无效数据
            if distance <= 0 or not math.isfinite(distance):
                continue
            # 扫描角范围过滤
            if abs(a) > half_angle:
                continue

            all_filtered.append((a, distance))

            if a >= 0:
                left_dists.append(distance)
            else:
                right_dists.append(distance)

        left_arr = np.array(left_dists) if left_dists else np.array([])
        right_arr = np.array(right_dists) if right_dists else np.array([])
        return left_arr, right_arr, all_filtered

    @staticmethod
    def _find_nearest(
        filtered: List[Tuple[float, float]],
    ) -> Tuple[float, float]:
        '''
        :brief 找到最近的有效扫描点
        :return (distance, angle_deg)
        '''
        if not filtered:
            return float('inf'), 0.0

        min_dist = float('inf')
        min_angle = 0.0
        for angle, dist in filtered:
            if dist < min_dist:
                min_dist = dist
                min_angle = angle
        return min_dist, min_angle

    @staticmethod
    def _normalize_angle(angle_deg: float) -> float:
        '''
        :brief 将角度归一化到 [-180, 180] 范围
        :param angle_deg: 输入角度 (deg)
        :return 归一化后的角度
        '''
        a = angle_deg % 360.0
        if a > 180.0:
            a -= 360.0
        return a

    # ------------------------------------------------------------------
    # 模式 1：避障
    # ------------------------------------------------------------------

    def _process_avoid(
        self,
        result: LidarResult,
        left_dists: np.ndarray,
        right_dists: np.ndarray,
    ) -> None:
        '''
        :brief 避障模式处理
        :desc 根据左右两侧障碍物距离决定转向，采用迟滞消除振荡
        '''
        speed = self._speed
        threshold = self._threshold

        left_min = left_dists.min() if len(left_dists) > 0 else float('inf')
        right_min = right_dists.min() if len(right_dists) > 0 else float('inf')

        left_blocked = left_min <= threshold
        right_blocked = right_min <= threshold

        if left_blocked and not right_blocked:
            # 左侧有障碍 → 右转
            result.linear_speed = speed / 6.0
            w = speed * 3.0
            result.angular_speed = -w
            if self._last_act not in (0, 1):
                result.angular_speed = w
            self._last_act = 1

        elif right_blocked and not left_blocked:
            # 右侧有障碍 → 左转
            result.linear_speed = speed / 6.0
            w = speed * 3.0
            result.angular_speed = w
            if self._last_act not in (0, 2):
                result.angular_speed = -w
            self._last_act = 2

        elif left_blocked and right_blocked:
            # 两侧都有障碍 → 原地转向（倾向左转以脱困）
            result.linear_speed = 0.0
            result.angular_speed = speed * 3.0
            self._last_act = 3

        else:
            # 无障碍 → 直行
            result.linear_speed = speed
            result.angular_speed = 0.0
            self._last_act = 0

    # ------------------------------------------------------------------
    # 模式 2：跟随
    # ------------------------------------------------------------------

    def _process_follow(
        self, result: LidarResult, nearest_dist: float, nearest_angle: float
    ) -> None:
        '''
        :brief 跟随模式处理
        :desc 距离 PID 控制前后速度，偏航 PID 控制转向
        '''
        speed = self._speed
        threshold = self._threshold

        # --- 距离 PID ---
        dist_error = threshold / 2.0 - nearest_dist
        if abs(dist_error) > 0.02:
            self._pid_dist.update(dist_error)
            result.linear_speed = self._clamp(
                self._pid_dist.output, -speed, speed
            )
        else:
            self._pid_dist.reset()
            result.linear_speed = 0.0

        # --- 偏航 PID ---
        angle_rad = math.radians(nearest_angle)
        if abs(nearest_angle) > 5.0:
            self._pid_yaw.update(angle_rad)
            result.angular_speed = self._clamp(
                self._pid_yaw.output, -speed * 6.0, speed * 6.0
            )
        else:
            self._pid_yaw.reset()
            result.angular_speed = 0.0

        # --- 输出死区 ---
        if abs(result.linear_speed) < 0.05:
            result.linear_speed = 0.0
        if abs(result.angular_speed) < 0.008:
            result.angular_speed = 0.0

    # ------------------------------------------------------------------
    # 模式 3：守卫
    # ------------------------------------------------------------------

    def _process_guard(
        self, result: LidarResult, nearest_dist: float, nearest_angle: float
    ) -> None:
        '''
        :brief 守卫模式处理
        :desc 纯偏航控制，始终面向最近物体，不前后移动
        '''
        result.linear_speed = 0.0

        angle_rad = math.radians(nearest_angle)
        if abs(nearest_angle) > 5.0:
            self._pid_yaw.update(angle_rad)
            result.angular_speed = self._clamp(
                self._pid_yaw.output,
                -self._speed * 6.0,
                self._speed * 6.0,
            )
        else:
            self._pid_yaw.reset()
            result.angular_speed = 0.0

        if abs(result.angular_speed) < 0.008:
            result.angular_speed = 0.0

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp(value: float, min_val: float, max_val: float) -> float:
        '''
        :brief 将值限制在 [min_val, max_val] 范围内
        '''
        return max(min_val, min(max_val, value))
