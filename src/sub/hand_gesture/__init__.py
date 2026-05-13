"""
:brief 手势识别子模块
:desc
    基于 MediaPipe Hands 的手势识别模块。订阅视频流通道获取帧数据，
    使用 MediaPipe 检测手部 21 个关键点，通过 GestureClassifier
    分类手势，并根据配置中的手势-动作映射发布相应控制事件。

:author AI
:date 2026/03/18
:version 1.0.1
:history
    1.0.1 - 2026/03/21
        :brief 修复_stop_recognizing: 移除_recognizing前置条件, 始终尝试取消视频订阅防止泄漏
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from core.init.submod import SubModule
from core.pub.event.vision import GestureDetectedEvent
from core.pub.states.vision import KEY_VISION_GESTURE_ACTIVE
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent

from .events import GestureStartEvent, GestureStopEvent, GestureActionEvent
from .states import (
    KEY_GESTURE_CURRENT,
    KEY_GESTURE_CONFIDENCE,
    KEY_GESTURE_HAND_COUNT,
    KEY_GESTURE_FRAME_COUNT,
)
from .gesture_classifier import GestureClassifier
from sub.logger import Logger

if TYPE_CHECKING:
    import numpy as np

logger = Logger.get_logger("HandGesture")

# 可选依赖
try:
    import mediapipe as mp
except ImportError:
    mp = None
    logger.debug("[HandGesture] mediapipe 未安装")

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import numpy as _np
except ImportError:
    _np = None


class HandGestureRecognizer(SubModule):
    """
    :brief 手势识别器
    :desc
        接收 GestureStartEvent 启动识别，订阅 video_stream 通道处理帧数据，
        使用 MediaPipe Hands 检测手部关键点，通过 GestureClassifier 分类手势，
        发布 GestureDetectedEvent 和可选的 GestureActionEvent。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "hand_gesture"

        self._recognizing: bool = False
        self._hands = None  # MediaPipe Hands 实例
        self._classifier: Optional[GestureClassifier] = None
        self._gesture_actions: Dict[str, str] = {}
        self._max_hands: int = 1
        self._detection_confidence: float = 0.7
        self._tracking_confidence: float = 0.5
        self._video_channel = None
        self._frame_count: int = 0
        self._last_gesture: str = ""
        self._last_process_time: float = 0.0
        self._throttle_interval: float = 0.05

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化手势识别模块
        """
        try:
            config = self._load_config("hand_gesture", kwargs)

            self._max_hands = config.get("max_hands", 1)
            self._detection_confidence = config.get("detection_confidence", 0.7)
            self._tracking_confidence = config.get("tracking_confidence", 0.5)
            self._gesture_actions = config.get("gestures", {})
            self._throttle_interval = config.get("throttle_interval", 0.05)

            # 初始化手势分类器
            self._classifier = GestureClassifier()

            # 初始化 MediaPipe Hands
            self._init_mediapipe()

            # 视频流通道
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # 初始化状态
            self.stateStore.set(KEY_VISION_GESTURE_ACTIVE, False)
            self.stateStore.set(KEY_GESTURE_CURRENT, "")
            self.stateStore.set(KEY_GESTURE_CONFIDENCE, 0.0)
            self.stateStore.set(KEY_GESTURE_HAND_COUNT, 0)
            self.stateStore.set(KEY_GESTURE_FRAME_COUNT, 0)

            self.subscribe_events()

            self._initialized = True
            logger.info("[HandGesture] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def _init_mediapipe(self) -> None:
        """
        :brief 初始化 MediaPipe Hands 检测器
        """
        if mp is None:
            logger.warning("[HandGesture] mediapipe 未安装，手势检测不可用")
            return

        try:
            self._hands = mp.solutions.hands.Hands(
                static_image_mode=False,
                max_num_hands=self._max_hands,
                min_detection_confidence=self._detection_confidence,
                min_tracking_confidence=self._tracking_confidence,
            )
            logger.info("[HandGesture] MediaPipe Hands 初始化成功")
        except Exception as e:
            logger.error(f"[HandGesture] MediaPipe Hands 初始化失败: {e}")
            self._hands = None

    def shutdown(self) -> None:
        self._stop_recognizing()

        if self._hands is not None:
            self._hands.close()
            self._hands = None

        self.unsubscribe_events()
        self._initialized = False
        logger.info("[HandGesture] 已关闭")

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(GestureStartEvent, self._on_start)
        self.eventBus.subscribe(GestureStopEvent, self._on_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(GestureStartEvent, self._on_start)
        self.eventBus.unsubscribe(GestureStopEvent, self._on_stop)

    # ============ 事件处理 ============

    def _on_start(self, event: GestureStartEvent) -> None:
        if self._hands is None:
            self._init_mediapipe()
            if self._hands is None:
                logger.error("[HandGesture] MediaPipe 不可用，无法启动手势识别")
                return

        if self._video_channel and not self._recognizing:
            self._video_channel.subscribe(self._process_frame)

        self._recognizing = True
        self._frame_count = 0
        self._last_gesture = ""
        self.stateStore.set(KEY_VISION_GESTURE_ACTIVE, True)
        logger.info("[HandGesture] 手势识别已启动")

    def _on_stop(self, event: GestureStopEvent) -> None:
        self._stop_recognizing()

    def _stop_recognizing(self) -> None:
        if self._video_channel:
            try:
                self._video_channel.unsubscribe(self._process_frame)
            except Exception as e:
                logger.warning(f"[HandGesture] 视频通道取消订阅失败: {e}")

        self._recognizing = False
        self._last_gesture = ""
        self.stateStore.set(KEY_VISION_GESTURE_ACTIVE, False)
        self.stateStore.set(KEY_GESTURE_CURRENT, "")
        self.stateStore.set(KEY_GESTURE_HAND_COUNT, 0)
        logger.info("[HandGesture] 手势识别已停止")

    # ============ 帧处理 ============

    def _process_frame(self, frame: "np.ndarray") -> None:
        """
        :brief 处理视频帧，检测手势
        :param frame: BGR 格式图像帧
        """
        if not self._recognizing or self._hands is None or cv2 is None or _np is None:
            return

        # 频率节流
        now = time.monotonic()
        if now - self._last_process_time < self._throttle_interval:
            return
        self._last_process_time = now

        try:
            self._frame_count += 1

            # BGR → RGB
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self._hands.process(rgb)

            hand_count = 0
            gesture_name = ""
            confidence = 0.0
            landmarks_list = []

            if results.multi_hand_landmarks:
                hand_count = len(results.multi_hand_landmarks)

                for hand_lms in results.multi_hand_landmarks:
                    # 提取 21 个关键点坐标
                    pts = _np.array(
                        [[lm.x, lm.y] for lm in hand_lms.landmark],
                        dtype=_np.float64,
                    )
                    landmarks_list.append(pts.tolist())

                    # 分类手势（取第一只手）
                    if self._classifier and not gesture_name:
                        gesture_name = self._classifier.classify(pts)
                        confidence = self._detection_confidence

            # 更新状态
            self.stateStore.set(KEY_GESTURE_HAND_COUNT, hand_count)
            self.stateStore.set(KEY_GESTURE_FRAME_COUNT, self._frame_count)

            if gesture_name and gesture_name != "unknown":
                self.stateStore.set(KEY_GESTURE_CURRENT, gesture_name)
                self.stateStore.set(KEY_GESTURE_CONFIDENCE, confidence)

                # 发布手势检测事件
                self.eventBus.publish(
                    GestureDetectedEvent(
                        source=self.module_name,
                        gesture_name=gesture_name,
                        confidence=confidence,
                        hand_landmarks=landmarks_list,
                    )
                )

                # 手势-动作映射
                if gesture_name in self._gesture_actions:
                    action = self._gesture_actions[gesture_name]
                    self._execute_action(gesture_name, action)

                self._last_gesture = gesture_name

            elif hand_count == 0 and self._last_gesture:
                # 手离开画面，清除当前手势
                self.stateStore.set(KEY_GESTURE_CURRENT, "")
                self.stateStore.set(KEY_GESTURE_CONFIDENCE, 0.0)
                self._last_gesture = ""

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _execute_action(self, gesture_name: str, action: str) -> None:
        """
        :brief 执行手势映射的动作
        :param gesture_name: 手势名称
        :param action: 动作名称
        """
        # 发布手势动作事件
        self.eventBus.publish(
            GestureActionEvent(
                source=self.module_name,
                gesture_name=gesture_name,
                action=action,
            )
        )

        # 内置动作映射
        if action == "stop":
            self.eventBus.publish(ChassisStopEvent(source=self.module_name))
        elif action == "forward":
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.2,
                    angular_speed=0.0,
                )
            )
        elif action == "speed_up":
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.4,
                    angular_speed=0.0,
                )
            )
        elif action == "turn_left":
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.1,
                    angular_speed=-0.5,
                )
            )
        elif action == "turn_right":
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.1,
                    angular_speed=0.5,
                )
            )
