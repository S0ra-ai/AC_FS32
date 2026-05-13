"""
:brief 跌倒检测子模块
:desc 基于 MoveNet Lightning (TFLite) 的人体姿态跌倒检测。
     使用关键点平均高度 + 3帧时序缓冲判定跌倒。
     替代 MediaPipe Pose (aarch64 不可用)。

:author AI
:date 2026/03/19
:version 1.0.2
:history
    1.0.2 - 2026/03/21
        :brief 修复_stop_detection: 移除_detecting前置条件, 始终尝试取消视频订阅防止泄漏
    1.0.1 - 2026/03/21
        :brief 修复 ChassisMoveEvent import 路径, _process_frame 线程安全, _trigger_alerts 锁保护
    1.0.0 - 2026/03/19
        :brief 初始版本，从 bak/ 迁移并适配事件驱动架构
"""

from __future__ import annotations

import os
import time
import threading
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from sub.logger import Logger

from .events import (
    FallDetectedEvent,
    FallDetectionStartEvent,
    FallDetectionStopEvent,
    FallRecoveredEvent,
)
from .states import (
    KEY_FALL_DETECTION_ACTIVE,
    KEY_FALL_DETECTED,
    KEY_FALL_DETECTION_FRAME_COUNT,
    KEY_FALL_AVG_HEIGHT,
)

logger = Logger.get_logger("FallDetection")

# Optional dependencies
try:
    import numpy as np
except ImportError:
    np = None

try:
    import cv2
except ImportError:
    cv2 = None

# Try tflite_runtime first, fall back to tensorflow.lite
_interpreter_class = None
try:
    from tflite_runtime.interpreter import Interpreter

    _interpreter_class = Interpreter
except ImportError:
    try:
        import tensorflow as tf

        _interpreter_class = tf.lite.Interpreter
    except ImportError:
        pass


class FallDetector(SubModule):
    """
    :brief 跌倒检测子模块
    :desc 使用 MoveNet Lightning TFLite 检测人体姿态，
         通过关键点平均Y坐标判定是否跌倒。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "fall_detection"

        self._detecting: bool = False
        self._interpreter = None
        self._input_details = None
        self._output_details = None
        self._video_channel = None

        # Detection state
        self._fall_buffer: list = []
        self._buffer_size: int = 3
        self._fall_threshold_ratio: float = 0.75
        self._confirm_count: int = 2
        self._is_fallen: bool = False
        self._frame_count: int = 0
        self._last_inference_time: float = 0.0
        self._throttle_interval: float = 0.1

        # Alerting
        self._enable_buzzer: bool = True
        self._enable_distress_motion: bool = False
        self._alert_cooldown: float = 10.0
        self._last_alert_time: float = 0.0

        self._lock = threading.Lock()

    def initialize(self, **kwargs: Any) -> None:
        """
        :brief 初始化跌倒检测模块
        :desc 加载配置、MoveNet 模型、订阅事件
        """
        try:
            config = self._load_config("fall_detection", overrides=kwargs)

            # Model path
            model_path = config.get("model_path", "")
            if not model_path:
                from config import MODEL_PATH

                model_path = os.path.join(MODEL_PATH, "movenet_lightning.tflite")

            # Detection params
            self._buffer_size = config.get("buffer_size", 3)
            self._confirm_count = config.get("confirm_count", 2)
            self._fall_threshold_ratio = config.get("fall_threshold_ratio", 0.75)
            self._throttle_interval = 1.0 / config.get("max_fps", 10)

            # Alert params
            self._enable_buzzer = config.get("enable_buzzer", True)
            self._enable_distress_motion = config.get("enable_distress_motion", False)
            self._alert_cooldown = config.get("alert_cooldown", 10.0)

            # Load model
            if not self._load_model(model_path):
                logger.warning("[FallDetection] 模型加载失败，模块将以无模型模式运行")

            # Get video channel
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # Init state
            self.stateStore.set(KEY_FALL_DETECTION_ACTIVE, False)
            self.stateStore.set(KEY_FALL_DETECTED, False)
            self.stateStore.set(KEY_FALL_DETECTION_FRAME_COUNT, 0)

            # Subscribe events
            self.subscribe_events()

            self._initialized = True
            logger.info("[FallDetection] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def shutdown(self) -> None:
        """
        :brief 关闭跌倒检测模块
        :desc 停止检测、取消事件订阅、释放模型
        """
        if not self._initialized:
            return

        try:
            self._stop_detection()
            self.unsubscribe_events()

            if self._interpreter is not None:
                self._interpreter = None
                logger.info("[FallDetection] 模型已释放")

            self._initialized = False
            logger.info("[FallDetection] 已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs: Any) -> None:
        """
        :brief 重启跌倒检测模块
        :desc 保存配置 → 关闭 → 恢复配置 → 重新初始化
        """
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ── Event subscription ──

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(FallDetectionStartEvent, self._on_start)
        self.eventBus.subscribe(FallDetectionStopEvent, self._on_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(FallDetectionStartEvent, self._on_start)
        self.eventBus.unsubscribe(FallDetectionStopEvent, self._on_stop)

    def _on_start(self, event: FallDetectionStartEvent) -> None:
        self._start_detection()

    def _on_stop(self, event: FallDetectionStopEvent) -> None:
        self._stop_detection()

    # ── Detection control ──

    def _start_detection(self) -> None:
        """
        :brief 启动跌倒检测
        :desc 订阅视频流，开始逐帧推理
        """
        if self._detecting:
            return

        if self._interpreter is None:
            logger.warning("[FallDetection] 无法启动：模型未加载")
            return

        if self._video_channel:
            self._video_channel.subscribe(self._process_frame)

        self._detecting = True
        self._fall_buffer.clear()
        self._is_fallen = False
        self._frame_count = 0

        self.stateStore.set(KEY_FALL_DETECTION_ACTIVE, True)
        self.stateStore.set(KEY_FALL_DETECTED, False)
        logger.info("[FallDetection] 检测已启动")

    def _stop_detection(self) -> None:
        """
        :brief 停止跌倒检测
        """
        if self._video_channel:
            try:
                self._video_channel.unsubscribe(self._process_frame)
            except Exception as e:
                logger.warning(f"[FallDetection] 视频通道取消订阅失败: {e}")

        self._detecting = False
        self.stateStore.set(KEY_FALL_DETECTION_ACTIVE, False)
        logger.info("[FallDetection] 检测已停止")

    # ── Model loading ──

    def _load_model(self, model_path: str) -> bool:
        """
        :brief 加载 MoveNet Lightning TFLite 模型
        :param model_path: 模型文件路径
        :return: 是否加载成功
        """
        if _interpreter_class is None:
            logger.error("[FallDetection] tflite-runtime 未安装")
            return False

        if not os.path.exists(model_path):
            logger.warning(f"[FallDetection] 模型文件不存在: {model_path}")
            return False

        try:
            self._interpreter = _interpreter_class(model_path=model_path)
            self._interpreter.allocate_tensors()
            self._input_details = self._interpreter.get_input_details()
            self._output_details = self._interpreter.get_output_details()

            input_shape = self._input_details[0]["shape"]
            logger.info(f"[FallDetection] MoveNet 模型已加载 (input: {input_shape})")
            return True

        except Exception as e:
            logger.error(f"[FallDetection] 模型加载失败: {e}")
            self._interpreter = None
            return False

    # ── Frame processing ──

    def _process_frame(self, frame) -> None:
        """
        :brief 处理视频帧，执行跌倒检测
        :param frame: numpy 图像帧 (BGR)
        :desc MoveNet 输出 [1, 1, 17, 3] 关键点 (y, x, confidence)。
             计算高置信度关键点的平均 Y 坐标，若超过阈值则标记为疑似跌倒。
             3帧缓冲中 >=confirm_count 帧标记跌倒则确认。
        """
        with self._lock:
            if not self._detecting or self._interpreter is None:
                return
        if np is None or cv2 is None:
            return

        # Throttle
        now = time.monotonic()
        with self._lock:
            if now - self._last_inference_time < self._throttle_interval:
                return
            self._last_inference_time = now
            self._frame_count += 1

        try:
            # Preprocess: resize to model input size (192x192 for Lightning)
            input_shape = self._input_details[0]["shape"]
            input_h, input_w = input_shape[1], input_shape[2]

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resized = cv2.resize(rgb, (input_w, input_h))

            input_dtype = self._input_details[0]["dtype"]
            if input_dtype == np.uint8:
                input_data = np.expand_dims(resized, axis=0).astype(np.uint8)
            else:
                input_data = np.expand_dims(resized, axis=0).astype(np.float32) / 255.0

            # Inference
            self._interpreter.set_tensor(self._input_details[0]["index"], input_data)
            self._interpreter.invoke()

            # Parse keypoints: shape [1, 1, 17, 3] → y, x, confidence
            keypoints = self._interpreter.get_tensor(self._output_details[0]["index"])
            kp = keypoints[0, 0]  # shape: [17, 3]

            # Filter by confidence
            confident_mask = kp[:, 2] > 0.2
            if np.sum(confident_mask) < 5:
                return

            avg_y = np.mean(kp[confident_mask, 0])  # Y is normalized 0-1

            self.stateStore.set(KEY_FALL_AVG_HEIGHT, round(float(avg_y), 3))
            with self._lock:
                self.stateStore.set(KEY_FALL_DETECTION_FRAME_COUNT, self._frame_count)

            is_fall_frame = avg_y > self._fall_threshold_ratio

            # 3-frame buffer logic
            with self._lock:
                self._fall_buffer.append(1 if is_fall_frame else 0)

                if len(self._fall_buffer) >= self._buffer_size:
                    fall_count = sum(self._fall_buffer[-self._buffer_size :])
                    self._fall_buffer = self._fall_buffer[-self._buffer_size :]

                    if fall_count >= self._confirm_count and not self._is_fallen:
                        self._is_fallen = True
                        self.stateStore.set(KEY_FALL_DETECTED, True)
                        logger.warning("[FallDetection] 检测到跌倒")

                        self.eventBus.publish(
                            FallDetectedEvent(
                                source=self.module_name,
                                avg_y=float(avg_y),
                                confidence=float(np.mean(kp[confident_mask, 2])),
                            )
                        )

                        self._trigger_alerts()

                    elif fall_count < self._confirm_count and self._is_fallen:
                        self._is_fallen = False
                        self.stateStore.set(KEY_FALL_DETECTED, False)
                        logger.info("[FallDetection] 跌倒恢复")

                        self.eventBus.publish(
                            FallRecoveredEvent(
                                source=self.module_name,
                            )
                        )

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    # ── Alert actions ──

    def _trigger_alerts(self) -> None:
        """
        :brief 触发跌倒警报（蜂鸣器 + 可选求救运动）
        :desc 受 alert_cooldown 冷却时间限制，避免重复告警
        """
        now = time.time()
        with self._lock:
            if now - self._last_alert_time < self._alert_cooldown:
                return
            self._last_alert_time = now

        if self._enable_buzzer:
            threading.Thread(target=self._buzzer_alert, daemon=True).start()

        if self._enable_distress_motion:
            threading.Thread(target=self._distress_motion, daemon=True).start()

    def _buzzer_alert(self) -> None:
        """
        :brief 蜂鸣器警报：连续短鸣 5 次
        """
        try:
            motor = self.get_hal_device("motor")
            if motor is None:
                return

            for _ in range(5):
                motor.set_buzzer(1000, 0.2)
                time.sleep(0.3)
        except Exception as e:
            logger.debug(f"[FallDetection] 蜂鸣器警报异常: {e}")

    def _distress_motion(self) -> None:
        """
        :brief 求救运动：前后摆动 3 次后停止
        """
        try:
            from sub.controller.events import ChassisMoveEvent

            for _ in range(3):
                self.eventBus.publish(
                    ChassisMoveEvent(
                        source=self.module_name,
                        linear_speed=0.15,
                        angular_speed=0.0,
                    )
                )
                time.sleep(0.3)
                self.eventBus.publish(
                    ChassisMoveEvent(
                        source=self.module_name,
                        linear_speed=-0.15,
                        angular_speed=0.0,
                    )
                )
                time.sleep(0.3)
            # Stop
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.0,
                    angular_speed=0.0,
                )
            )
        except Exception as e:
            logger.debug(f"[FallDetection] 求救运动异常: {e}")
