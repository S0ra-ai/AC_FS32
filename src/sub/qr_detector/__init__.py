'''
:brief QR 码检测子模块
:desc 基于 OpenCV QRCodeDetector 的实时 QR 码识别。
     支持连续检测和去重，零额外依赖。

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from __future__ import annotations

import time
from typing import Any, Dict, TYPE_CHECKING

from core.init.submod import SubModule

from .events import QRDetectionStartEvent, QRDetectionStopEvent, QRCodeDetectedEvent
from .states import (
    KEY_QR_DETECTION_ACTIVE,
    KEY_QR_LAST_DATA,
    KEY_QR_DETECTION_COUNT,
)
from sub.logger import Logger

if TYPE_CHECKING:
    import numpy as np

logger = Logger.get_logger("QRDetector")

# 可选依赖
try:
    import cv2
except ImportError:
    cv2 = None
    logger.debug("[QRDetector] opencv-python 未安装")

try:
    from pyzbar import pyzbar as _pyzbar
except ImportError:
    _pyzbar = None


class QRDetector(SubModule):
    '''
    :brief QR 码检测器
    :desc
        接收 QRDetectionStartEvent 启动检测，订阅 video_stream 通道处理帧数据，
        使用 cv2.QRCodeDetector 解码 QR 码，对结果去重后发布 QRCodeDetectedEvent。
        若 cv2.QRCodeDetector 检测失败，自动回退到 pyzbar（如可用）。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "qr_detector"

        self._detecting: bool = False
        self._detector = None  # cv2.QRCodeDetector 实例
        self._use_pyzbar: bool = False
        self._video_channel = None
        self._last_inference_time: float = 0.0
        self._throttle_interval: float = 0.2  # 默认 5 FPS
        self._last_detected_data: Dict[str, float] = {}  # data -> timestamp，用于去重
        self._dedup_cooldown: float = 3.0
        self._frame_count: int = 0
        self._detection_count: int = 0

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化 QR 码检测模块
        '''
        try:
            config = self._load_config("qr_detector", kwargs)

            self._throttle_interval = 1.0 / max(config.get("max_fps", 5), 1)
            self._dedup_cooldown = config.get("dedup_cooldown", 3.0)

            # 初始化检测器：优先 OpenCV，回退 pyzbar
            self._init_detector()

            # 视频流通道
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # 初始化状态
            self.stateStore.set(KEY_QR_DETECTION_ACTIVE, False)
            self.stateStore.set(KEY_QR_LAST_DATA, "")
            self.stateStore.set(KEY_QR_DETECTION_COUNT, 0)

            self.subscribe_events()

            self._initialized = True
            logger.info("[QRDetector] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def _init_detector(self) -> None:
        '''
        :brief 初始化 QR 码检测后端
        :desc 优先使用 cv2.QRCodeDetector，不可用时回退到 pyzbar
        '''
        self._use_pyzbar = False
        self._detector = None

        if cv2 is not None:
            try:
                self._detector = cv2.QRCodeDetector()
                logger.info("[QRDetector] 使用 cv2.QRCodeDetector")
                return
            except Exception as e:
                logger.warning(f"[QRDetector] cv2.QRCodeDetector 初始化失败: {e}")

        if _pyzbar is not None:
            self._use_pyzbar = True
            logger.info("[QRDetector] 回退使用 pyzbar")
            return

        logger.warning("[QRDetector] 无可用 QR 码检测后端 (需要 opencv-python 或 pyzbar)")

    def shutdown(self) -> None:
        '''
        :brief 关闭 QR 码检测模块
        '''
        self._stop_detecting()

        self._detector = None
        self.unsubscribe_events()

        self._initialized = False
        logger.info("[QRDetector] 已关闭")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启 QR 码检测模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(QRDetectionStartEvent, self._on_start)
        self.eventBus.subscribe(QRDetectionStopEvent, self._on_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(QRDetectionStartEvent, self._on_start)
        self.eventBus.unsubscribe(QRDetectionStopEvent, self._on_stop)

    # ============ 事件处理 ============

    def _on_start(self, event: QRDetectionStartEvent) -> None:
        '''
        :brief 处理 QR 码检测启动事件
        '''
        if self._detector is None and not self._use_pyzbar:
            self._init_detector()
            if self._detector is None and not self._use_pyzbar:
                logger.error("[QRDetector] 无可用检测后端，无法启动")
                return

        if self._video_channel and not self._detecting:
            self._video_channel.subscribe(self._process_frame)

        self._detecting = True
        self._frame_count = 0
        self._last_detected_data.clear()
        self.stateStore.set(KEY_QR_DETECTION_ACTIVE, True)
        logger.info("[QRDetector] QR 码检测已启动")

    def _on_stop(self, event: QRDetectionStopEvent) -> None:
        '''
        :brief 处理 QR 码检测停止事件
        '''
        self._stop_detecting()

    def _stop_detecting(self) -> None:
        '''
        :brief 停止检测并取消视频流订阅
        '''
        if self._detecting and self._video_channel:
            self._video_channel.unsubscribe(self._process_frame)

        self._detecting = False
        self._last_detected_data.clear()
        self.stateStore.set(KEY_QR_DETECTION_ACTIVE, False)
        logger.info("[QRDetector] QR 码检测已停止")

    # ============ 帧处理 ============

    def _process_frame(self, frame: "np.ndarray") -> None:
        '''
        :brief 处理视频帧，检测 QR 码
        :param frame: BGR 格式图像帧
        '''
        if not self._detecting:
            return

        # 频率节流
        now = time.monotonic()
        if now - self._last_inference_time < self._throttle_interval:
            return
        self._last_inference_time = now
        self._frame_count += 1

        try:
            if self._use_pyzbar:
                self._detect_pyzbar(frame)
            elif self._detector is not None:
                self._detect_opencv(frame)
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _detect_opencv(self, frame: "np.ndarray") -> None:
        '''
        :brief 使用 cv2.QRCodeDetector 检测 QR 码
        :param frame: BGR 格式图像帧
        '''
        data, points, _ = self._detector.detectAndDecode(frame)

        if not data:
            return

        if not self._dedup_check(data):
            return

        h, w = frame.shape[:2]
        norm_points = self._normalize_points(points, w, h)
        cx, cy = self._compute_center(norm_points)

        self._publish_detection(data, cx, cy, norm_points)

    def _detect_pyzbar(self, frame: "np.ndarray") -> None:
        '''
        :brief 使用 pyzbar 检测 QR 码（回退方案）
        :param frame: BGR 格式图像帧
        '''
        decoded_list = _pyzbar.decode(frame)

        for obj in decoded_list:
            try:
                data = obj.data.decode("utf-8", errors="replace")
            except Exception:
                continue

            if not data or not self._dedup_check(data):
                continue

            h, w = frame.shape[:2]
            norm_points = []
            if obj.polygon:
                norm_points = [
                    (round(float(pt.x) / w, 4), round(float(pt.y) / h, 4))
                    for pt in obj.polygon
                ]

            cx, cy = self._compute_center(norm_points)
            self._publish_detection(data, cx, cy, norm_points)

    # ============ 辅助方法 ============

    def _dedup_check(self, data: str) -> bool:
        '''
        :brief 去重检查：相同内容在冷却时间内不重复发布
        :param data: QR 码解码内容
        :return True 表示应发布，False 表示应跳过
        '''
        now = time.time()

        if data in self._last_detected_data:
            if now - self._last_detected_data[data] < self._dedup_cooldown:
                return False

        self._last_detected_data[data] = now

        # 清理过期条目
        cutoff = now - self._dedup_cooldown * 3
        self._last_detected_data = {
            k: v for k, v in self._last_detected_data.items() if v > cutoff
        }

        return True

    @staticmethod
    def _normalize_points(points, width: int, height: int) -> list:
        '''
        :brief 将像素坐标归一化到 0-1 范围
        :param points: cv2.QRCodeDetector 返回的顶点数组
        :param width: 帧宽度
        :param height: 帧高度
        :return 归一化的 (x, y) 元组列表
        '''
        norm = []
        if points is not None and len(points) > 0:
            for pt in points[0]:
                norm.append((
                    round(float(pt[0]) / width, 4),
                    round(float(pt[1]) / height, 4),
                ))
        return norm

    @staticmethod
    def _compute_center(norm_points: list) -> tuple:
        '''
        :brief 计算归一化顶点的中心坐标
        :param norm_points: 归一化的 (x, y) 元组列表
        :return (center_x, center_y)
        '''
        if norm_points:
            cx = sum(p[0] for p in norm_points) / len(norm_points)
            cy = sum(p[1] for p in norm_points) / len(norm_points)
            return round(cx, 4), round(cy, 4)
        return 0.5, 0.5

    def _publish_detection(self, data: str, cx: float, cy: float,
                           norm_points: list) -> None:
        '''
        :brief 发布 QR 码检测结果
        '''
        self._detection_count += 1

        self.stateStore.set(KEY_QR_LAST_DATA, data)
        self.stateStore.set(KEY_QR_DETECTION_COUNT, self._detection_count)

        self.eventBus.publish(QRCodeDetectedEvent(
            source=self.module_name,
            qr_data=data,
            center_x=cx,
            center_y=cy,
            polygon_points=norm_points,
            frame_id=self._frame_count,
        ))

        logger.info(f"[QRDetector] 检测到 QR 码: {data[:50]}")
