"""
:brief 巡线子模块
:desc
    基于多 ROI 区域扫描的巡线模块。对图像底部多个水平条带进行颜色检测，
    按权重加权计算线的偏移量，通过 PID 控制底盘转向实现巡线。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, TYPE_CHECKING

from core.EventBus import Event
from core.init.submod import SubModule
from core.pub.event.vision import (
    TrackingStartEvent,
    TrackingStopEvent,
    TrackingResultEvent,
    TrackingLostEvent,
)
from core.pub.states.vision import (
    KEY_VISION_LINE_FOLLOWING_ACTIVE,
    KEY_VISION_TRACKING_ACTIVE,
    KEY_VISION_TRACKING_TARGET_TYPE,
    KEY_VISION_TRACKING_TARGET_VALUE,
)
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent
from core.utils.pid_controller import PIDController
from core.utils.color_detector import ColorDetector
from sub.logger import Logger

if TYPE_CHECKING:
    import numpy as np

logger = Logger.get_logger("LineFollowing")


# ================================================================
# Events
# ================================================================


@dataclass
class LineFollowingStartEvent(Event):
    """巡线启动事件"""

    target_color: str = "black"


@dataclass
class LineFollowingStopEvent(Event):
    """巡线停止事件"""

    pass


# ================================================================
# States
# ================================================================

"""
巡线目标颜色
:type str
:values 颜色名称，如 "black"、"red"
"""
KEY_LINE_TARGET_COLOR = "line_following.target_color"

"""
巡线偏移量（归一化）
:type float
:values -1.0 到 1.0，负值表示偏左，正值表示偏右
"""
KEY_LINE_OFFSET = "line_following.offset"

"""
巡线是否检测到线
:type bool
:values True - 检测到线 | False - 未检测到
"""
KEY_LINE_DETECTED = "line_following.detected"

"""
巡线丢失计数
:type int
:values 连续未检测到线的帧数
"""
KEY_LINE_LOST_COUNT = "line_following.lost_count"


# ================================================================
# Main Class
# ================================================================


class LineFollower(SubModule):
    """
    :brief 巡线控制器
    :desc
        接收 TrackingStartEvent(target_type="line") 或 LineFollowingStartEvent 启动巡线，
        订阅 video_stream 通道，在多个 ROI 区域检测目标线颜色，
        加权计算偏移量后通过 PID 控制底盘转向。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "line_following"

        self._following: bool = False
        self._target_color: str = "black"
        self._color_detector: Optional[ColorDetector] = None
        self._pid: Optional[PIDController] = None
        self._speed: float = 0.2
        self._roi_zones: List[Dict] = []
        self._weight_sum: float = 1.0
        self._lost_count: int = 0
        self._max_lost_count: int = 30
        self._video_channel = None

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化巡线模块
        """
        try:
            config = self._load_config("line_following", kwargs)

            self._target_color = config.get("target_color", "black")
            self._speed = config.get("speed", 0.2)
            self._max_lost_count = config.get("max_lost_count", 30)

            color_thresholds = config.get("color_thresholds", {})
            min_contour_area = config.get("min_contour_area", 50)

            # ROI 区域配置
            self._roi_zones = config.get(
                "roi_zones",
                [
                    {"y_start": 0.90, "y_end": 0.95, "weight": 1.0},
                    {"y_start": 0.80, "y_end": 0.85, "weight": 0.8},
                    {"y_start": 0.70, "y_end": 0.75, "weight": 0.6},
                ],
            )
            self._weight_sum = sum(z.get("weight", 1.0) for z in self._roi_zones)
            if self._weight_sum == 0:
                self._weight_sum = 1.0

            # 颜色检测器
            self._color_detector = ColorDetector(
                color_thresholds=color_thresholds,
                min_contour_area=min_contour_area,
                blur_kernel_size=3,
            )

            # PID 控制器
            pid_cfg = config.get("pid", {})
            self._pid = PIDController(
                kp=pid_cfg.get("kp", 0.008),
                ki=pid_cfg.get("ki", 0.0),
                kd=pid_cfg.get("kd", 0.002),
            )

            # 视频流通道
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # 初始化状态
            self.stateStore.set(KEY_VISION_LINE_FOLLOWING_ACTIVE, False)
            self.stateStore.set(KEY_LINE_TARGET_COLOR, self._target_color)
            self.stateStore.set(KEY_LINE_DETECTED, False)
            self.stateStore.set(KEY_LINE_LOST_COUNT, 0)

            self.subscribe_events()

            self._initialized = True
            logger.info("[LineFollower] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def shutdown(self) -> None:
        self._stop_following()
        self.unsubscribe_events()
        self._initialized = False
        logger.info("[LineFollower] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.subscribe(TrackingStopEvent, self._on_tracking_stop)
        self.eventBus.subscribe(LineFollowingStartEvent, self._on_line_start)
        self.eventBus.subscribe(LineFollowingStopEvent, self._on_line_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.unsubscribe(TrackingStopEvent, self._on_tracking_stop)
        self.eventBus.unsubscribe(LineFollowingStartEvent, self._on_line_start)
        self.eventBus.unsubscribe(LineFollowingStopEvent, self._on_line_stop)

    # ============ 事件处理 ============

    def _on_tracking_start(self, event: TrackingStartEvent) -> None:
        if event.target_type != "line":
            return
        self._start_following(event.target_value or self._target_color)

    def _on_tracking_stop(self, event: TrackingStopEvent) -> None:
        if event.target_type != "line":
            return
        self._stop_following()

    def _on_line_start(self, event: LineFollowingStartEvent) -> None:
        self._start_following(event.target_color or self._target_color)

    def _on_line_stop(self, event: LineFollowingStopEvent) -> None:
        self._stop_following()

    def _start_following(self, target_color: str) -> None:
        self._target_color = target_color
        self._lost_count = 0

        if self._pid:
            self._pid.reset()

        if self._video_channel and not self._following:
            self._video_channel.subscribe(self._process_frame)

        self._following = True
        self.stateStore.set(KEY_VISION_LINE_FOLLOWING_ACTIVE, True)
        self.stateStore.set(KEY_VISION_TRACKING_ACTIVE, True)
        self.stateStore.set(KEY_VISION_TRACKING_TARGET_TYPE, "line")
        self.stateStore.set(KEY_VISION_TRACKING_TARGET_VALUE, self._target_color)
        self.stateStore.set(KEY_LINE_TARGET_COLOR, self._target_color)

        logger.info(f"[LineFollower] 开始巡线，目标颜色: {self._target_color}")

    def _stop_following(self) -> None:
        if self._following and self._video_channel:
            self._video_channel.unsubscribe(self._process_frame)

        self._following = False
        self._lost_count = 0

        self.stateStore.set(KEY_VISION_LINE_FOLLOWING_ACTIVE, False)
        self.stateStore.set(KEY_LINE_DETECTED, False)
        self.stateStore.set(KEY_LINE_LOST_COUNT, 0)

        self.eventBus.publish(ChassisStopEvent(source=self.module_name))
        logger.info("[LineFollower] 巡线已停止")

    # ============ 帧处理 ============

    def _process_frame(self, frame: "np.ndarray") -> None:
        """
        :brief 处理视频帧，多 ROI 加权巡线
        :param frame: BGR 格式图像帧
        """
        if not self._following or self._color_detector is None:
            return

        try:
            h, w = frame.shape[:2]
            centroid_sum = 0.0
            weight_detected = 0.0
            any_detected = False

            for zone in self._roi_zones:
                y_start = zone.get("y_start", 0.9)
                y_end = zone.get("y_end", 0.95)
                weight = zone.get("weight", 1.0)

                result = self._color_detector.detect_in_roi(
                    frame,
                    self._target_color,
                    y_start=y_start,
                    y_end=y_end,
                )

                if result is not None:
                    cx, cy, bw, bh = result
                    centroid_sum += cx * weight
                    weight_detected += weight
                    any_detected = True

            if any_detected and weight_detected > 0:
                self._lost_count = 0
                self.stateStore.set(KEY_LINE_DETECTED, True)
                self.stateStore.set(KEY_LINE_LOST_COUNT, 0)

                # 加权质心
                center_x = centroid_sum / weight_detected
                offset = (center_x - w / 2.0) / (w / 2.0)  # 归一化 -1 到 1
                self.stateStore.set(KEY_LINE_OFFSET, offset)

                # PID 控制
                angular_speed = 0.0
                if self._pid:
                    angular_speed = self._pid.compute(offset * 100)
                    angular_speed = max(-2.0, min(2.0, angular_speed))

                self.eventBus.publish(
                    ChassisMoveEvent(
                        source=self.module_name,
                        linear_speed=self._speed,
                        angular_speed=angular_speed,
                    )
                )

                # 发布追踪结果
                self.eventBus.publish(
                    TrackingResultEvent(
                        source=self.module_name,
                        target_type="line",
                        x=center_x / w,
                        y=0.85,
                        found=True,
                        confidence=weight_detected / self._weight_sum,
                    )
                )

            else:
                # 未检测到线
                self._lost_count += 1
                self.stateStore.set(KEY_LINE_DETECTED, False)
                self.stateStore.set(KEY_LINE_LOST_COUNT, self._lost_count)

                self.eventBus.publish(
                    TrackingResultEvent(
                        source=self.module_name,
                        target_type="line",
                        found=False,
                    )
                )

                if self._lost_count >= self._max_lost_count:
                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
                    self.eventBus.publish(
                        TrackingLostEvent(
                            source=self.module_name,
                            target_type="line",
                            reason=f"连续 {self._lost_count} 帧未检测到线",
                        )
                    )
                    self._lost_count = 0

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")
