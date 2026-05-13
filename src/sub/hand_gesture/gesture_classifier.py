"""
:brief 手势分类器
:desc
    基于 MediaPipe 21 个手部关键点的手势分类。
    通过计算每根手指的弯曲角度判断手指伸展/弯曲状态，
    进而匹配预定义手势模式。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import math
from typing import List
from sub.logger import Logger

logger = Logger.get_logger("GestureClassifier")

try:
    import numpy as np
except ImportError:
    np = None
    logger.warning("[GestureClassifier] numpy 未安装")


def _vector_2d_angle(v1: "np.ndarray", v2: "np.ndarray") -> float:
    """
    :brief 计算两个二维向量的夹角（度）
    :param v1: 向量1
    :param v2: 向量2
    :return: 夹角（0-180度）
    """
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    cos_angle = np.dot(v1, v2) / (norm1 * norm2)
    cos_angle = np.clip(cos_angle, -1.0, 1.0)
    return math.degrees(math.acos(cos_angle))


def _compute_finger_angles(landmarks: "np.ndarray") -> List[float]:
    """
    :brief 计算五根手指的弯曲角度
    :desc
        基于 MediaPipe 21 个手部关键点坐标，
        计算每根手指的弯曲角度（度）。
        landmarks 形状：(21, 2) 或 (21, 3)，取前两维 (x, y)。
    :param landmarks: 关键点坐标数组
    :return: [拇指角, 食指角, 中指角, 无名指角, 小指角]
    """
    pts = landmarks[:, :2]  # 只取 x, y

    angles = []

    # 拇指: 关键点 0, 2, 4
    angle = _vector_2d_angle(
        pts[4] - pts[0],
        pts[2] - pts[0],
    )
    angles.append(angle)

    # 食指: 关键点 0, 6, 7, 8
    angle = _vector_2d_angle(
        pts[0] - pts[6],
        pts[7] - pts[8],
    )
    angles.append(angle)

    # 中指: 关键点 0, 10, 11, 12
    angle = _vector_2d_angle(
        pts[0] - pts[10],
        pts[11] - pts[12],
    )
    angles.append(angle)

    # 无名指: 关键点 0, 14, 15, 16
    angle = _vector_2d_angle(
        pts[0] - pts[14],
        pts[15] - pts[16],
    )
    angles.append(angle)

    # 小指: 关键点 0, 18, 19, 20
    angle = _vector_2d_angle(
        pts[0] - pts[18],
        pts[19] - pts[20],
    )
    angles.append(angle)

    return [abs(a) for a in angles]


class GestureClassifier:
    """
    :brief 手势分类器
    :desc
        通过手指弯曲角度匹配预定义手势。
        支持识别：fist, open_palm, thumbs_up, peace, ok 等手势。
    """

    # 角度阈值
    THR_BENT = 65.0  # 手指弯曲阈值（大于此值认为弯曲）
    THR_THUMB = 10.0  # 拇指弯曲阈值
    THR_SLIGHT = 49.0  # 轻微弯曲阈值

    def classify(self, hand_landmarks: "np.ndarray") -> str:
        """
        :brief 从 21 个手部关键点分类手势
        :param hand_landmarks: (21, 2) 或 (21, 3) 的关键点坐标数组
        :return: 手势名称字符串，无法识别时返回 "unknown"
        """
        if np is None:
            return "unknown"

        if hand_landmarks is None or len(hand_landmarks) < 21:
            return "unknown"

        try:
            landmarks = np.array(hand_landmarks, dtype=np.float64)
            angles = _compute_finger_angles(landmarks)
            return self._match_gesture(angles)
        except Exception as e:
            logger.debug(f"[GestureClassifier] 分类失败: {e}")
            return "unknown"

    def _match_gesture(self, angles: List[float]) -> str:
        """
        :brief 根据五指角度匹配手势
        :param angles: [拇指, 食指, 中指, 无名指, 小指] 的角度列表
        :return: 手势名称
        """
        thumb, index, middle, ring, pinky = angles

        # fist: 所有手指弯曲
        if (
            thumb > self.THR_THUMB
            and index > self.THR_BENT
            and middle > self.THR_BENT
            and ring > self.THR_BENT
            and pinky > self.THR_BENT
        ):
            return "fist"

        # open_palm (five): 所有手指伸展
        if (
            thumb < self.THR_SLIGHT
            and index < self.THR_SLIGHT
            and middle < self.THR_SLIGHT
            and ring < self.THR_SLIGHT
            and pinky < self.THR_SLIGHT
        ):
            return "open_palm"

        # thumbs_up: 仅拇指伸展
        if (
            thumb < self.THR_THUMB
            and index > self.THR_BENT
            and middle > self.THR_BENT
            and ring > self.THR_BENT
            and pinky > self.THR_BENT
        ):
            return "thumbs_up"

        # peace (two): 食指+中指伸展，其余弯曲
        if (
            thumb > self.THR_THUMB
            and index < self.THR_SLIGHT
            and middle < self.THR_SLIGHT
            and ring > self.THR_BENT
            and pinky > self.THR_BENT
        ):
            return "peace"

        # one: 仅食指伸展
        if (
            thumb > self.THR_THUMB
            and index < self.THR_SLIGHT
            and middle > self.THR_BENT
            and ring > self.THR_BENT
            and pinky > self.THR_BENT
        ):
            return "one"

        # three: 食指+中指+无名指伸展
        if (
            thumb > self.THR_THUMB
            and index < self.THR_SLIGHT
            and middle < self.THR_SLIGHT
            and ring < self.THR_SLIGHT
            and pinky > self.THR_BENT
        ):
            return "three"

        # four: 除拇指外全部伸展
        if (
            thumb > self.THR_THUMB
            and index < self.THR_SLIGHT
            and middle < self.THR_SLIGHT
            and ring < self.THR_SLIGHT
            and pinky < self.THR_SLIGHT
        ):
            return "four"

        # ok: 拇指+食指接近（圆圈），其余伸展
        if (
            thumb < self.THR_SLIGHT
            and index < self.THR_SLIGHT
            and middle > self.THR_BENT
            and ring > self.THR_BENT
            and pinky > self.THR_BENT
        ):
            return "ok"

        # six: 拇指+小指伸展，其余弯曲
        if (
            thumb < self.THR_THUMB
            and index > self.THR_BENT
            and middle > self.THR_BENT
            and ring > self.THR_BENT
            and pinky < self.THR_SLIGHT
        ):
            return "six"

        return "unknown"
