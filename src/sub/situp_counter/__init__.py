'''
:brief 仰卧起坐计数子模块
:desc 基于 MoveNet Lightning (TFLite) 的人体姿态仰卧起坐计数。
     使用肩-髋坐标差 + cos角度阈值 + 多帧去抖的状态机算法。
     支持语音播报引导、倒计时、MQTT 数据上报。
     替代 MediaPipe Pose (aarch64 不可用)。

:author AI
:date 2026/03/19
:version 1.0.1
:history
    1.0.1 - 2026/03/21
        :brief 修复 TTSRequestEvent import 路径, _counting 线程安全
    1.0.0 - 2026/03/19
        :brief 初始版本，从 bak/puppyfit_ws 迁移并适配事件驱动架构
'''
from __future__ import annotations

import os
import time
import threading
from typing import Any, Optional

from core.init.submod import SubModule
from sub.logger import Logger

from .events import (
    SitupStartEvent,
    SitupStopEvent,
    SitupCountUpdateEvent,
    SitupSessionEndEvent,
)
from .states import (
    KEY_SITUP_ACTIVE,
    KEY_SITUP_COUNT,
    KEY_SITUP_STATE,
    KEY_SITUP_DIRECTION,
    KEY_SITUP_INITIALIZED,
    KEY_SITUP_FRAME_COUNT,
)
from .counter_engine import SitupCounterEngine

logger = Logger.get_logger("SitupCounter")

# Optional dependencies
try:
    import numpy as np
except ImportError:
    np = None

try:
    import cv2
except ImportError:
    cv2 = None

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


class SitupCounter(SubModule):
    '''
    :brief 仰卧起坐计数子模块
    :desc 使用 MoveNet Lightning TFLite 检测人体姿态，
         通过肩-髋坐标状态机进行仰卧起坐计数。
         支持语音引导、倒计时、鼓励播报、会话数据上报。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "situp_counter"

        self._counting: bool = False
        self._interpreter = None
        self._input_details = None
        self._output_details = None
        self._video_channel = None

        # Engine
        self._engine: Optional[SitupCounterEngine] = None

        # Session tracking
        self._session_start_time: float = 0.0
        self._last_count: int = 0
        self._count_timestamps: list = []

        # Timer
        self._duration_sec: int = 60
        self._timer: Optional[threading.Timer] = None

        # TTS config
        self._enable_tts: bool = True
        self._encourage_interval: int = 10
        self._last_encourage_count: int = 0

        # Frame throttling
        self._last_inference_time: float = 0.0
        self._throttle_interval: float = 0.1
        self._frame_count: int = 0

        # MQTT reporting
        self._enable_mqtt_report: bool = True

        # Servo positioning (dog platform only)
        self._servo_enabled: bool = False
        self._servo_type: str = "bus"
        self._camera_servo_id: int = 1
        self._observe_position: int = 500
        self._rest_position: int = 150
        self._servo_duration_ms: int = 800

        self._lock = threading.Lock()

    def initialize(self, **kwargs: Any) -> None:
        '''
        :brief 初始化仰卧起坐计数模块
        :desc 加载配置、MoveNet 模型、初始化计数引擎、订阅事件
        '''
        try:
            config = self._load_config("situp_counter", overrides=kwargs)

            # Model path
            model_path = config.get("model_path", "")
            if not model_path:
                from config import MODEL_PATH
                model_path = os.path.join(MODEL_PATH, "movenet_lightning.tflite")

            # Engine params
            self._engine = SitupCounterEngine(
                up_angle=config.get("up_angle", 0.42),
                down_angle=config.get("down_angle", 0.87),
                motion_frames=config.get("motion_frames", 3),
                init_length=config.get("init_length", 4),
                init_angle_tolerance=config.get("init_angle_tolerance", 0.005),
                min_confidence=config.get("min_confidence", 0.2),
            )

            # Session params
            self._duration_sec = config.get("default_duration_sec", 60)
            self._throttle_interval = 1.0 / config.get("max_fps", 10)

            # TTS params
            self._enable_tts = config.get("enable_tts", True)
            self._encourage_interval = config.get("encourage_interval", 10)

            # MQTT
            self._enable_mqtt_report = config.get("enable_mqtt_report", True)

            # Servo config (dog platform only)
            servo_cfg = config.get("servo", {})
            self._servo_enabled = servo_cfg.get("enabled", False)
            self._servo_type = servo_cfg.get("type", "bus")
            self._camera_servo_id = servo_cfg.get("camera_servo_id", 1)
            self._observe_position = servo_cfg.get("observe_position", 500)
            self._rest_position = servo_cfg.get("rest_position", 150)
            self._servo_duration_ms = servo_cfg.get("duration_ms", 800)

            # Only enable servo on dog platform (platform_type == 2)
            if self._servo_enabled:
                platform = self.get_platform()
                if platform != 2:  # Not dog platform
                    self._servo_enabled = False
                    logger.info("[SitupCounter] 非小狗平台，禁用舵机定位")

            # Load model
            if not self._load_model(model_path):
                logger.warning("[SitupCounter] 模型加载失败，模块将以无模型模式运行")

            # Get video channel
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # Init state store
            self.stateStore.set(KEY_SITUP_ACTIVE, False)
            self.stateStore.set(KEY_SITUP_COUNT, 0)
            self.stateStore.set(KEY_SITUP_STATE, "idle")
            self.stateStore.set(KEY_SITUP_DIRECTION, "unknown")
            self.stateStore.set(KEY_SITUP_INITIALIZED, False)
            self.stateStore.set(KEY_SITUP_FRAME_COUNT, 0)

            # Subscribe events
            self.subscribe_events()

            self._initialized = True
            logger.info("[SitupCounter] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")

    def shutdown(self) -> None:
        '''
        :brief 关闭仰卧起坐计数模块
        '''
        if not self._initialized:
            return

        try:
            self._stop_counting(publish_end=False)
            self.unsubscribe_events()

            if self._interpreter is not None:
                self._interpreter = None
                logger.info("[SitupCounter] 模型已释放")

            self._move_servo_to_rest()

            self._initialized = False
            logger.info("[SitupCounter] 已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs: Any) -> None:
        '''
        :brief 重启仰卧起坐计数模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ── Event subscription ──

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(SitupStartEvent, self._on_start)
        self.eventBus.subscribe(SitupStopEvent, self._on_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(SitupStartEvent, self._on_start)
        self.eventBus.unsubscribe(SitupStopEvent, self._on_stop)

    def _on_start(self, event: SitupStartEvent) -> None:
        duration = event.duration_sec if event.duration_sec > 0 else self._duration_sec
        self._start_counting(duration_sec=duration)

    def _on_stop(self, event: SitupStopEvent) -> None:
        self._stop_counting(publish_end=True)

    # ── Counting control ──

    def _start_counting(self, duration_sec: int = 60) -> None:
        '''
        :brief 启动仰卧起坐计数
        :param duration_sec: 倒计时秒数
        :desc 重置引擎、订阅视频流、启动倒计时、语音引导
        '''
        with self._lock:
            if self._counting:
                logger.warning("[SitupCounter] 已在计数中")
                return

        if self._interpreter is None:
            logger.warning("[SitupCounter] 无法启动：模型未加载")
            return

        # Reset engine
        self._engine.reset()
        self._last_count = 0
        self._last_encourage_count = 0
        self._count_timestamps.clear()
        self._frame_count = 0
        self._session_start_time = time.monotonic()

        # Subscribe to video
        if self._video_channel:
            self._video_channel.subscribe(self._process_frame)

        with self._lock:
            self._counting = True
        self._duration_sec = duration_sec

        # Update state
        self.stateStore.set(KEY_SITUP_ACTIVE, True)
        self.stateStore.set(KEY_SITUP_COUNT, 0)
        self.stateStore.set(KEY_SITUP_STATE, "init")
        self.stateStore.set(KEY_SITUP_INITIALIZED, False)

        # Servo positioning (dog platform)
        self._move_servo_to_observe()

        # TTS guidance
        self._speak("收到，请在摄像头前躺好，准备开始仰卧起坐")

        logger.info(f"[SitupCounter] 计数已启动 (倒计时 {duration_sec}s)")

    def _stop_counting(self, publish_end: bool = True) -> None:
        '''
        :brief 停止仰卧起坐计数
        :param publish_end: 是否发布会话结束事件
        '''
        with self._lock:
            if not self._counting:
                return

        # Cancel timer
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

        # Unsubscribe from video
        if self._video_channel:
            self._video_channel.unsubscribe(self._process_frame)

        with self._lock:
            self._counting = False

        # Calculate stats
        total_count = self._engine.count if self._engine else 0
        duration = time.monotonic() - self._session_start_time
        avg_interval = 0.0
        if total_count > 1 and len(self._count_timestamps) > 1:
            intervals = [
                self._count_timestamps[i] - self._count_timestamps[i - 1]
                for i in range(1, len(self._count_timestamps))
            ]
            avg_interval = sum(intervals) / len(intervals)

        # Update state
        self.stateStore.set(KEY_SITUP_ACTIVE, False)
        self.stateStore.set(KEY_SITUP_STATE, "stopped")

        if publish_end:
            # TTS announce result
            self._speak(f"时间到，你做了{total_count}个仰卧起坐，太棒了！")

            # Publish session end event
            self.eventBus.publish(SitupSessionEndEvent(
                source=self.module_name,
                total_count=total_count,
                duration_sec=round(duration, 1),
                direction=self._engine.direction if self._engine else "unknown",
                avg_interval=round(avg_interval, 2),
            ))

            # MQTT report
            self._report_session(total_count, duration, avg_interval)

        # Servo reset (dog platform)
        self._move_servo_to_rest()

        logger.info(f"[SitupCounter] 计数已停止 (总计 {total_count} 个, 耗时 {duration:.1f}s)")

    def _on_timer_expired(self) -> None:
        '''
        :brief 倒计时结束回调
        '''
        logger.info("[SitupCounter] 倒计时结束")
        self._stop_counting(publish_end=True)

    # ── Model loading ──

    def _load_model(self, model_path: str) -> bool:
        '''
        :brief 加载 MoveNet Lightning TFLite 模型
        :param model_path: 模型文件路径
        :return: 是否加载成功
        '''
        if _interpreter_class is None:
            logger.error("[SitupCounter] tflite-runtime 未安装")
            return False

        if not os.path.exists(model_path):
            logger.warning(f"[SitupCounter] 模型文件不存在: {model_path}")
            return False

        try:
            self._interpreter = _interpreter_class(model_path=model_path)
            self._interpreter.allocate_tensors()
            self._input_details = self._interpreter.get_input_details()
            self._output_details = self._interpreter.get_output_details()

            input_shape = self._input_details[0]['shape']
            logger.info(f"[SitupCounter] MoveNet 模型已加载 (input: {input_shape})")
            return True

        except Exception as e:
            logger.error(f"[SitupCounter] 模型加载失败: {e}")
            self._interpreter = None
            return False

    # ── Frame processing ──

    def _process_frame(self, frame) -> None:
        '''
        :brief 处理视频帧
        :param frame: numpy 图像帧 (BGR)
        :desc 两阶段处理：
             1. 未初始化 → process_init (检测人体方向+阈值)
             2. 已初始化 → process_frame (状态机计数)
        '''
        with self._lock:
            if not self._counting or self._interpreter is None:
                return
        if np is None or cv2 is None:
            return

        # Throttle
        now = time.monotonic()
        if now - self._last_inference_time < self._throttle_interval:
            return
        self._last_inference_time = now

        try:
            self._frame_count += 1
            self.stateStore.set(KEY_SITUP_FRAME_COUNT, self._frame_count)

            # Run MoveNet inference
            keypoints = self._run_inference(frame)
            if keypoints is None:
                return

            if not self._engine.initialized:
                # Phase 1: Init
                if self._engine.process_init(keypoints):
                    self._on_initialized()
            else:
                # Phase 2: Count
                count_changed = self._engine.process_frame(keypoints)
                if count_changed:
                    self._on_count_changed()

                # Update state
                self.stateStore.set(KEY_SITUP_STATE, self._engine.state)

                # Publish periodic update
                self._publish_count_update()

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _run_inference(self, frame):
        '''
        :brief 运行 MoveNet 推理
        :param frame: BGR 图像帧
        :return: keypoints shape [17, 3] 或 None
        '''
        input_shape = self._input_details[0]['shape']
        input_h, input_w = input_shape[1], input_shape[2]

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (input_w, input_h))

        input_dtype = self._input_details[0]['dtype']
        if input_dtype == np.uint8:
            input_data = np.expand_dims(resized, axis=0).astype(np.uint8)
        else:
            input_data = np.expand_dims(resized, axis=0).astype(np.float32) / 255.0

        self._interpreter.set_tensor(self._input_details[0]['index'], input_data)
        self._interpreter.invoke()

        keypoints = self._interpreter.get_tensor(self._output_details[0]['index'])
        return keypoints[0, 0]  # shape: [17, 3]

    # ── Callbacks ──

    def _on_initialized(self) -> None:
        '''
        :brief 初始化完成回调（检测到人体方向）
        '''
        direction = self._engine.direction
        self.stateStore.set(KEY_SITUP_INITIALIZED, True)
        self.stateStore.set(KEY_SITUP_DIRECTION, direction)
        self.stateStore.set(KEY_SITUP_STATE, "down")

        dir_name = "左侧" if direction == "left" else "右侧"
        self._speak(f"检测到你了，面朝{dir_name}，开始计数！")

        # Start countdown timer
        if self._duration_sec > 0:
            self._timer = threading.Timer(self._duration_sec, self._on_timer_expired)
            self._timer.daemon = True
            self._timer.start()

        logger.info(f"[SitupCounter] 初始化完成 (方向: {direction})")

    def _on_count_changed(self) -> None:
        '''
        :brief 计数变化回调
        '''
        count = self._engine.count
        self._count_timestamps.append(time.monotonic())
        self.stateStore.set(KEY_SITUP_COUNT, count)

        # Encouragement at intervals
        if (self._enable_tts and
                self._encourage_interval > 0 and
                count > 0 and
                count % self._encourage_interval == 0 and
                count != self._last_encourage_count):
            self._last_encourage_count = count
            self._speak(f"已经{count}个了，继续加油！")

        logger.debug(f"[SitupCounter] 计数: {count}")

    def _publish_count_update(self) -> None:
        '''
        :brief 发布计数更新事件
        '''
        if not self._engine:
            return

        current_count = self._engine.count
        if current_count == self._last_count and self._frame_count % 30 != 0:
            return
        self._last_count = current_count

        self.eventBus.publish(SitupCountUpdateEvent(
            source=self.module_name,
            count=current_count,
            state=self._engine.state,
            direction=self._engine.direction,
            initialized=self._engine.initialized,
        ))

    # ── Servo positioning ──

    def _move_servo_to_observe(self) -> None:
        '''
        :brief 移动舵机到仰卧起坐观测位置
        :desc 仅小狗平台生效，移动摄像头舵机使其对准地面用户
        '''
        if not self._servo_enabled:
            return
        try:
            motor = self.get_hal_device("motor")
            if motor is None:
                logger.warning("[SitupCounter] 无法获取电机设备")
                return
            if self._servo_type == "bus":
                motor.bus_servo_set_position(
                    self._servo_duration_ms,
                    [[self._camera_servo_id, self._observe_position]]
                )
            else:
                motor.pwm_servo_set_position(
                    self._servo_duration_ms,
                    [[self._camera_servo_id, self._observe_position]]
                )
            logger.info(f"[SitupCounter] 舵机已移动到观测位置 (id={self._camera_servo_id}, pos={self._observe_position})")
        except Exception as e:
            logger.warning(f"[SitupCounter] 舵机定位失败: {e}")

    def _move_servo_to_rest(self) -> None:
        '''
        :brief 复位舵机到初始位置
        '''
        if not self._servo_enabled:
            return
        try:
            motor = self.get_hal_device("motor")
            if motor is None:
                return
            if self._servo_type == "bus":
                motor.bus_servo_set_position(
                    self._servo_duration_ms,
                    [[self._camera_servo_id, self._rest_position]]
                )
            else:
                motor.pwm_servo_set_position(
                    self._servo_duration_ms,
                    [[self._camera_servo_id, self._rest_position]]
                )
            logger.info(f"[SitupCounter] 舵机已复位 (id={self._camera_servo_id}, pos={self._rest_position})")
        except Exception as e:
            logger.warning(f"[SitupCounter] 舵机复位失败: {e}")

    # ── TTS ──

    def _speak(self, text: str) -> None:
        '''
        :brief 通过 TTS 播报文字
        :param text: 播报文本
        '''
        if not self._enable_tts:
            return

        try:
            from sub.text_to_speech.events import TTSRequestEvent
            self.eventBus.publish(TTSRequestEvent(
                source=self.module_name,
                text=text,
            ))
        except ImportError:
            logger.debug(f"[SitupCounter] TTS 事件未定义，跳过播报: {text}")

    # ── MQTT reporting ──

    def _report_session(self, total_count: int, duration: float, avg_interval: float) -> None:
        '''
        :brief 通过 MQTT 上报会话数据
        '''
        if not self._enable_mqtt_report:
            return

        try:
            from sub.mqtt_client.events import MqttPublishEvent
            import json

            payload = json.dumps({
                "type": "situp",
                "reps": total_count,
                "duration": round(duration, 1),
                "avg_interval": round(avg_interval, 2),
                "direction": self._engine.direction if self._engine else "unknown",
                "timestamp": time.time(),
            })

            self.eventBus.publish(MqttPublishEvent(
                source=self.module_name,
                topic="fitness",
                payload=payload,
            ))
        except ImportError:
            logger.debug("[SitupCounter] MQTT 事件未定义，跳过上报")
        except Exception as e:
            logger.debug(f"[SitupCounter] MQTT 上报异常: {e}")
