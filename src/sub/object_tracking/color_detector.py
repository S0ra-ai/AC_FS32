'''
:brief [已弃用] 颜色检测器 — 请使用 core.utils.color_detector
:desc 此文件已迁移至 core/utils/color_detector.py，保留仅为兼容过渡。
      新代码请使用: from core.utils.color_detector import ColorDetector

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from sub.logger import Logger

logger = Logger.get_logger("ColorDetector")

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None
    logger.warning("[ColorDetector] cv2/numpy 未安装，颜色检测不可用")


class ColorDetector:
    '''
    :brief LAB 颜色空间目标检测器
    :desc
        将图像转换至 LAB 颜色空间后，根据预设阈值创建二值掩码，
        通过轮廓检测定位目标区域，返回最大轮廓的质心与外接矩形。
    '''

    def __init__(
        self,
        color_thresholds: Dict[str, List[int]],
        min_contour_area: int = 100,
        blur_kernel_size: int = 5,
    ):
        '''
        :brief 初始化颜色检测器
        :param color_thresholds: 颜色阈值字典 {name: [L_min, L_max, A_min, A_max, B_min, B_max]}
        :param min_contour_area: 最小轮廓面积（像素）
        :param blur_kernel_size: 高斯模糊核大小
        '''
        self.thresholds = color_thresholds
        self.min_contour_area = min_contour_area
        self.blur_kernel_size = blur_kernel_size

    def detect(
        self, frame: "np.ndarray", target_color: str
    ) -> Optional[Tuple[int, int, int, int]]:
        '''
        :brief 在帧中检测目标颜色
        :param frame: BGR 格式图像帧
        :param target_color: 目标颜色名称（需在 thresholds 中已注册）
        :return: (cx, cy, w, h) 质心坐标与外接矩形宽高，未检测到返回 None
        '''
        if cv2 is None or np is None:
            return None

        if target_color not in self.thresholds:
            logger.warning(f"[ColorDetector] 未知颜色: {target_color}")
            return None

        thresh = self.thresholds[target_color]
        lower = np.array([thresh[0], thresh[2], thresh[4]], dtype=np.uint8)
        upper = np.array([thresh[1], thresh[3], thresh[5]], dtype=np.uint8)

        # BGR → LAB
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)

        # 高斯模糊降噪
        k = self.blur_kernel_size
        blurred = cv2.GaussianBlur(lab, (k, k), k)

        # 二值掩码
        mask = cv2.inRange(blurred, lower, upper)

        # 形态学处理（去噪 + 连通）
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        mask = cv2.erode(mask, kernel)
        mask = cv2.dilate(mask, kernel)

        # 查找轮廓
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

        if not contours:
            return None

        # 筛选面积并取最大
        valid = [(c, cv2.contourArea(c)) for c in contours]
        valid = [(c, a) for c, a in valid if a > self.min_contour_area]

        if not valid:
            return None

        largest, _ = max(valid, key=lambda x: x[1])

        # 外接矩形与质心
        x, y, w, h = cv2.boundingRect(largest)
        cx = x + w // 2
        cy = y + h // 2

        return (cx, cy, w, h)

    def detect_in_roi(
        self,
        frame: "np.ndarray",
        target_color: str,
        y_start: float,
        y_end: float,
        x_start: float = 0.0,
        x_end: float = 1.0,
    ) -> Optional[Tuple[int, int, int, int]]:
        '''
        :brief 在指定 ROI 区域内检测目标颜色
        :param frame: BGR 格式图像帧
        :param target_color: 目标颜色名称
        :param y_start: ROI 纵向起始比例 (0-1)
        :param y_end: ROI 纵向结束比例 (0-1)
        :param x_start: ROI 横向起始比例 (0-1)
        :param x_end: ROI 横向结束比例 (0-1)
        :return: (cx, cy, w, h) 相对于原图的质心坐标与宽高，未检测到返回 None
        '''
        if cv2 is None or np is None:
            return None

        h_img, w_img = frame.shape[:2]
        y0 = int(y_start * h_img)
        y1 = int(y_end * h_img)
        x0 = int(x_start * w_img)
        x1 = int(x_end * w_img)

        roi = frame[y0:y1, x0:x1]
        result = self.detect(roi, target_color)

        if result is None:
            return None

        cx, cy, w, h = result
        # 转换为原图坐标
        return (cx + x0, cy + y0, w, h)
