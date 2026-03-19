'''
:brief 仰卧起坐计数核心引擎
:desc 基于肩-髋 X 坐标差和 cos 角度阈值的状态机计数算法。
     参考 bak/puppyfit_ws/src/pose_counter/pose_counter/core/situp_counter.py。
     使用 MoveNet 17 关键点中的肩(5,6)和髋(11,12)进行判定。

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 从 bak/puppyfit_ws 迁移并适配，去除 mediapipe 依赖
'''
from __future__ import annotations

import math
from typing import Optional, Tuple

# MoveNet Lightning 关键点索引 (17 keypoints)
KP_LEFT_SHOULDER = 5
KP_RIGHT_SHOULDER = 6
KP_LEFT_HIP = 11
KP_RIGHT_HIP = 12

# 方向常量
DIR_UNKNOWN = "unknown"
DIR_LEFT = "left"
DIR_RIGHT = "right"

# 状态常量
STATE_DOWN = "down"
STATE_UP = "up"


class SitupCounterEngine:
    '''
    :brief 仰卧起坐计数状态机
    :desc 通过肩部相对于髋部的 X 坐标位移来判定仰卧起坐的 UP/DOWN 状态。
         初始化时自动检测人体朝向（左/右），并根据朝向计算阈值。
         需要连续 motion_frames 帧确认才会切换状态，防止误判。
    '''

    def __init__(
        self,
        up_angle: float = 0.42,
        down_angle: float = 0.87,
        motion_frames: int = 3,
        init_length: int = 4,
        init_angle_tolerance: float = 0.005,
        min_confidence: float = 0.2,
    ):
        '''
        :brief 初始化计数引擎
        :param up_angle: cos(65°) 坐起判定阈值
        :param down_angle: cos(30°) 躺下判定阈值
        :param motion_frames: 连续确认帧数
        :param init_length: 初始化所需帧数
        :param init_angle_tolerance: 初始化期间最大方差容忍度
        :param min_confidence: 关键点最低置信度
        '''
        self._up_angle = up_angle
        self._down_angle = down_angle
        self._motion_frames = motion_frames
        self._init_length = init_length
        self._init_angle_tolerance = init_angle_tolerance
        self._min_confidence = min_confidence

        self.reset()

    def reset(self) -> None:
        '''
        :brief 重置引擎状态
        '''
        self._init_state: bool = False
        self._direction: str = DIR_UNKNOWN
        self._state: str = STATE_DOWN
        self._count: int = 0

        # Thresholds (calculated during init)
        self._swap_up: float = 0.0
        self._swap_down: float = 0.0

        # Debounce counters
        self._up_count: int = 0
        self._down_count: int = 0

        # Init accumulation
        self._init_shoulder_xs: list = []
        self._init_hip_xs: list = []

    @property
    def initialized(self) -> bool:
        return self._init_state

    @property
    def direction(self) -> str:
        return self._direction

    @property
    def state(self) -> str:
        return self._state

    @property
    def count(self) -> int:
        return self._count

    def _extract_keypoints(
        self, keypoints
    ) -> Optional[Tuple[float, float, float, float]]:
        '''
        :brief 从 MoveNet 关键点数组中提取肩和髋的 X 坐标
        :param keypoints: shape [17, 3] (y, x, confidence)
        :return: (left_shoulder_x, right_shoulder_x, left_hip_x, right_hip_x) 或 None
        '''
        required = [KP_LEFT_SHOULDER, KP_RIGHT_SHOULDER, KP_LEFT_HIP, KP_RIGHT_HIP]

        for kp_idx in required:
            if keypoints[kp_idx, 2] < self._min_confidence:
                return None

        ls_x = float(keypoints[KP_LEFT_SHOULDER, 1])
        rs_x = float(keypoints[KP_RIGHT_SHOULDER, 1])
        lh_x = float(keypoints[KP_LEFT_HIP, 1])
        rh_x = float(keypoints[KP_RIGHT_HIP, 1])

        return (ls_x, rs_x, lh_x, rh_x)

    def process_init(self, keypoints) -> bool:
        '''
        :brief 初始化阶段：检测人体方向，计算 UP/DOWN 阈值
        :param keypoints: MoveNet 关键点 shape [17, 3]
        :return: True 如果初始化完成
        :desc 需要连续 init_length 帧稳定数据。
             通过肩部和髋部的平均 X 坐标差判定面朝方向。
        '''
        if self._init_state:
            return True

        result = self._extract_keypoints(keypoints)
        if result is None:
            self._init_shoulder_xs.clear()
            self._init_hip_xs.clear()
            return False

        ls_x, rs_x, lh_x, rh_x = result
        shoulder_x = (ls_x + rs_x) / 2.0
        hip_x = (lh_x + rh_x) / 2.0

        self._init_shoulder_xs.append(shoulder_x)
        self._init_hip_xs.append(hip_x)

        if len(self._init_shoulder_xs) < self._init_length:
            return False

        # Check variance
        recent_shoulders = self._init_shoulder_xs[-self._init_length:]
        variance = max(recent_shoulders) - min(recent_shoulders)
        if variance > self._init_angle_tolerance:
            self._init_shoulder_xs.clear()
            self._init_hip_xs.clear()
            return False

        # Calculate average positions
        avg_shoulder_x = sum(recent_shoulders) / len(recent_shoulders)
        avg_hip_x = sum(self._init_hip_xs[-self._init_length:]) / self._init_length

        # Determine direction
        diff = avg_shoulder_x - avg_hip_x
        if abs(diff) < 0.01:
            self._init_shoulder_xs.clear()
            self._init_hip_xs.clear()
            return False

        if diff > 0:
            self._direction = DIR_RIGHT
            self._swap_up = diff * self._up_angle + avg_hip_x
            self._swap_down = diff * self._down_angle + avg_hip_x
        else:
            self._direction = DIR_LEFT
            self._swap_up = avg_hip_x - abs(diff) * self._up_angle
            self._swap_down = avg_hip_x - abs(diff) * self._down_angle

        self._init_state = True
        self._state = STATE_DOWN
        return True

    def process_frame(self, keypoints) -> bool:
        '''
        :brief 处理单帧，更新计数
        :param keypoints: MoveNet 关键点 shape [17, 3]
        :return: True 如果计数发生变化
        :desc 根据方向和当前状态，检查肩部 X 坐标是否越过阈值。
             连续 motion_frames 帧确认后才切换状态。
        '''
        if not self._init_state:
            return False

        result = self._extract_keypoints(keypoints)
        if result is None:
            return False

        ls_x, rs_x, lh_x, rh_x = result
        shoulder_x = (ls_x + rs_x) / 2.0

        count_changed = False

        if self._direction == DIR_RIGHT:
            count_changed = self._process_right(shoulder_x)
        elif self._direction == DIR_LEFT:
            count_changed = self._process_left(shoulder_x)

        return count_changed

    def _process_right(self, shoulder_x: float) -> bool:
        '''
        :brief 处理右向（肩X > 髋X）的帧
        :return: True 如果计数变化
        '''
        count_changed = False

        if self._state == STATE_DOWN:
            if shoulder_x <= self._swap_up:
                self._up_count += 1
                if self._up_count >= self._motion_frames:
                    self._state = STATE_UP
                    self._count += 1
                    self._up_count = 0
                    count_changed = True
            else:
                self._up_count = 0

        elif self._state == STATE_UP:
            if shoulder_x >= self._swap_down:
                self._down_count += 1
                if self._down_count >= self._motion_frames:
                    self._state = STATE_DOWN
                    self._down_count = 0
            else:
                self._down_count = 0

        return count_changed

    def _process_left(self, shoulder_x: float) -> bool:
        '''
        :brief 处理左向（肩X < 髋X）的帧
        :return: True 如果计数变化
        '''
        count_changed = False

        if self._state == STATE_DOWN:
            if shoulder_x >= self._swap_up:
                self._up_count += 1
                if self._up_count >= self._motion_frames:
                    self._state = STATE_UP
                    self._count += 1
                    self._up_count = 0
                    count_changed = True
            else:
                self._up_count = 0

        elif self._state == STATE_UP:
            if shoulder_x <= self._swap_down:
                self._down_count += 1
                if self._down_count >= self._motion_frames:
                    self._state = STATE_DOWN
                    self._down_count = 0
            else:
                self._down_count = 0

        return count_changed
