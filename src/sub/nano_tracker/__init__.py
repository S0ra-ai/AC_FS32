"""
:brief 通用目标追踪子模块
:desc 基于 OpenCV TrackerNano (NanoTrack ONNX) 的轻量级目标追踪。
     支持任意目标的实时追踪和 PID 跟踪控制。
     从 bak/ 迁移并适配事件驱动架构。

:author AI
:date 2026/03/19
:version 1.0.2
:history
    1.0.2 - 2026/03/21
        :brief 模型文件存在性验证 + TrackingStartEvent 发布 + 模型缺失安全拒绝
    1.0.1 - 2026/03/21
        :brief 修复模型路径: 默认 model_dir 补全 model_nanotrack 子目录
    1.0.0 - 2026/03/19
        :brief 初始版本
"""

from __future__ import annotations

import os
import threading
import time
from typing import Optional, Tuple, Any, TYPE_CHECKING

import cv2
import numpy as np

from core.init.submod import SubModule
from config import MODEL_PATH
from sub.logger import Logger

# 公共事件
from core.pub.event.vision import (
    TrackingStartEvent,
    TrackingResultEvent,
    TrackingLostEvent,
    TrackingStopEvent,
)

# 底盘事件
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent

# 模块私有事件
from .events import NanoTrackStartEvent, NanoTrackStopEvent

# 状态键
from .states import (
    KEY_NANO_TRACKER_ACTIVE,
    KEY_NANO_TRACKER_STATE,
    KEY_NANO_TRACKER_TARGET_X,
    KEY_NANO_TRACKER_TARGET_Y,
    KEY_NANO_TRACKER_TARGET_WIDTH,
    KEY_NANO_TRACKER_TARGET_HEIGHT,
    KEY_NANO_TRACKER_LOST_COUNT,
    KEY_NANO_TRACKER_FRAME_COUNT,
    STATE_IDLE,
    STATE_TRACKING,
    STATE_LOST,
    DEFAULT_MAX_LOST_FRAMES,
    DEFAULT_MAX_LINEAR_SPEED,
    DEFAULT_MAX_ANGULAR_SPEED,
    DEFAULT_ANGULAR_DEAD_ZONE,
    DEFAULT_TARGET_AREA_RATIO,
)

logger = Logger.get_logger("NanoTracker")


class SimplePID:
    """
    :brief 简易 PID 控制器
    :desc 用于线速度和角速度的闭环控制
    """

    def __init__(self, kp: float, ki: float, kd: float, output_min: float, output_max: float):
        """
        :brief 初始化 PID 控制器
        :param kp: 比例系数
        :param ki: 积分系数
        :param kd: 微分系数
        :param output_min: 输出下限
        :param output_max: 输出上限
        """
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.output_min = output_min
        self.output_max = output_max
        self._integral: float = 0.0
        self._prev_error: float = 0.0

    def compute(self, error: float, dt: float) -> float:
        """
        :brief 计算 PID 输出
        :param error: 当前误差
        :param dt: 时间步长（秒）
        :return: 经过限幅的控制输出
        """
        if dt <= 0:
            return 0.0

        # 比例项
        p = self.kp * error

        # 积分项（带抗饱和）
        self._integral += error * dt
        integral_limit = (self.output_max - self.output_min) / 2.0
        self._integral = max(-integral_limit, min(integral_limit, self._integral))
        i = self.ki * self._integral

        # 微分项
        d = self.kd * (error - self._prev_error) / dt
        self._prev_error = error

        # 限幅输出
        output = p + i + d
        return max(self.output_min, min(self.output_max, output))

    def reset(self) -> None:
        """
        :brief 重置 PID 内部状态
        """
        self._integral = 0.0
        self._prev_error = 0.0


class NanoTracker(SubModule):
    """
    :brief NanoTrack 通用目标追踪控制器
    :desc
        基于 OpenCV TrackerNano 的轻量级目标追踪模块。
        通过事件系统接收初始目标框，订阅视频流进行逐帧追踪，
        使用 PID 控制器输出底盘控制指令（可选自动跟随模式）。

    :attention
        - 需要 OpenCV contrib 模块（cv2.TrackerNano）
        - 需要 NanoTrack ONNX 模型文件（backbone + neckhead）
        - 需要摄像头提供视频流
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "NanoTracker"

        # 状态机
        self._state: str = STATE_IDLE
        self._lock: threading.Lock = threading.Lock()

        # TrackerNano 实例
        self._tracker: Optional[Any] = None
        self._tracker_params: Optional[Any] = None

        # 视频通道
        self._video_channel: Optional[Any] = None
        self._frame_subscribed: bool = False

        # 追踪数据（锁保护）
        self._current_bbox: Optional[Tuple[int, int, int, int]] = None
        self._frame_width: int = 0
        self._frame_height: int = 0
        self._lost_count: int = 0
        self._frame_count: int = 0

        # PID 控制器
        self._angular_pid: Optional[SimplePID] = None
        self._linear_pid: Optional[SimplePID] = None
        self._last_control_time: float = 0.0

        # 配置参数
        self._auto_follow: bool = False
        self._max_lost_frames: int = DEFAULT_MAX_LOST_FRAMES
        self._max_linear_speed: float = DEFAULT_MAX_LINEAR_SPEED
        self._max_angular_speed: float = DEFAULT_MAX_ANGULAR_SPEED
        self._angular_dead_zone: int = DEFAULT_ANGULAR_DEAD_ZONE
        self._target_area_ratio: float = DEFAULT_TARGET_AREA_RATIO

        # 模型路径
        self._backbone_path: str = ""
        self._neckhead_path: str = ""

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 NanoTracker 模块
        :param kwargs: 配置覆盖参数
        """
        try:
            # 1. 加载配置
            config = self._load_config("nano_tracker", overrides=kwargs)
            self._apply_config(config)

            # 2. 解析模型路径
            self._resolve_model_paths(config)

            # 3. 初始化 TrackerNano 参数
            self._init_tracker_params()

            # 4. 初始化 PID 控制器
            self._init_pid_controllers(config)

            # 5. 重置状态
            self._set_state(STATE_IDLE)
            self._reset_tracking_data()
            self._last_control_time = time.time()

            # 6. 获取视频通道
            self._video_channel = self._main_controller.get_channel("video_stream")

            # 7. 订阅事件
            self.subscribe_events()

            self._initialized = True
            logger.info("[NanoTrack] 模块初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E7001")
            raise

    def shutdown(self) -> None:
        """
        :brief 关闭 NanoTracker 模块
        """
        try:
            # 停止追踪
            if self._state != STATE_IDLE:
                self._stop_tracking(reason="模块关闭")

            # 取消视频帧订阅
            self._unsubscribe_video()

            # 取消事件订阅
            self.unsubscribe_events()

            # 释放追踪器
            self._tracker = None

            self._initialized = False
            logger.info("[NanoTrack] 模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E7002")

    def restart(self, **kwargs) -> None:
        """
        :brief 重启模块
        :param kwargs: 新配置参数
        """
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        """
        :brief 订阅所需事件
        """
        self.eventBus.subscribe(NanoTrackStartEvent, self._on_nano_track_start)
        self.eventBus.subscribe(NanoTrackStopEvent, self._on_nano_track_stop)
        self.eventBus.subscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.subscribe(TrackingStopEvent, self._on_tracking_stop)

    def unsubscribe_events(self) -> None:
        """
        :brief 取消订阅事件
        """
        self.eventBus.unsubscribe(NanoTrackStartEvent, self._on_nano_track_start)
        self.eventBus.unsubscribe(NanoTrackStopEvent, self._on_nano_track_stop)
        self.eventBus.unsubscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.unsubscribe(TrackingStopEvent, self._on_tracking_stop)

    # ============ 事件处理 ============

    def _on_nano_track_start(self, event: NanoTrackStartEvent) -> None:
        """
        :brief 处理 NanoTrack 启动事件
        :param event: NanoTrackStartEvent，包含初始目标框
        """
        if event.bbox is None:
            logger.warning("[NanoTrack] 启动事件缺少 bbox，忽略")
            return

        with self._lock:
            if self._state == STATE_TRACKING:
                logger.info("[NanoTrack] 已在追踪中，重新初始化目标")

            self._auto_follow = event.auto_follow or self._auto_follow

        self._start_tracking(event.bbox)

    def _on_nano_track_stop(self, event: NanoTrackStopEvent) -> None:
        """
        :brief 处理 NanoTrack 停止事件
        """
        logger.info("[NanoTrack] 收到停止指令")
        self._stop_tracking(reason="手动停止")

    def _on_tracking_start(self, event: TrackingStartEvent) -> None:
        """
        :brief 处理通用追踪启动事件（target_type="nano" 时响应）
        :param event: TrackingStartEvent
        """
        if event.target_type != "nano":
            return
        logger.info("[NanoTrack] 收到通用追踪启动事件 (target_type=nano)，等待 bbox")

    def _on_tracking_stop(self, event: TrackingStopEvent) -> None:
        """
        :brief 处理通用追踪停止事件（target_type="nano" 时响应）
        :param event: TrackingStopEvent
        """
        if event.target_type != "nano":
            return
        self._stop_tracking(reason="通用停止事件")

    # ============ 追踪控制 ============

    def _start_tracking(self, bbox: Tuple[int, int, int, int]) -> None:
        """
        :brief 启动追踪
        :param bbox: (x, y, w, h) 初始目标框（像素坐标）
        """
        # 模型不可用时拒绝启动追踪
        if not getattr(self, "_model_available", False):
            logger.error("[NanoTrack] 模型文件缺失，无法启动追踪")
            from core.pub.event.lifecycle import SubmoduleErrorEvent

            self.eventBus.publish(
                SubmoduleErrorEvent(
                    source=self.module_name,
                    module_name=self.module_name,
                    error_type="MODEL_MISSING",
                    error_message="NanoTrack 模型文件缺失，追踪功能不可用",
                    recoverable=False,
                )
            )
            return

        try:
            # 创建新的追踪器实例
            self._tracker = cv2.TrackerNano_create(self._tracker_params)

            # 订阅视频帧（会在回调中初始化追踪器）
            with self._lock:
                self._current_bbox = bbox
                self._lost_count = 0
                self._frame_count = 0
                self._pending_init_bbox = bbox
                self._tracker_initialized = False
                self._set_state(STATE_TRACKING)
                self._last_control_time = time.time()

            self._subscribe_video()

            # 发布追踪启动事件
            self.eventBus.publish(
                TrackingStartEvent(
                    source=self.module_name,
                    target_type="nano",
                )
            )

            logger.info(f"[NanoTrack] 开始追踪，初始框: {bbox}")
            self._update_state_store()

        except Exception as e:
            logger.error(f"[NanoTrack] 启动追踪失败: {e}")
            self.handle_error(e, fatal=False, error_code="E7003")

    def _stop_tracking(self, reason: str = "") -> None:
        """
        :brief 停止追踪
        :param reason: 停止原因
        """
        with self._lock:
            was_tracking = self._state != STATE_IDLE
            self._set_state(STATE_IDLE)
            self._reset_tracking_data()

        # 取消视频帧订阅
        self._unsubscribe_video()

        # 释放追踪器
        self._tracker = None

        if was_tracking:
            # 停止底盘运动
            if self._auto_follow:
                self.eventBus.publish(ChassisStopEvent(source=self.module_name))

            # 发布追踪停止事件
            self.eventBus.publish(
                TrackingStopEvent(
                    source=self.module_name,
                    target_type="nano",
                )
            )

            self._update_state_store()
            logger.info(f"[NanoTrack] 追踪已停止，原因: {reason}")

    # ============ 视频帧处理 ============

    def _subscribe_video(self) -> None:
        """
        :brief 订阅视频流通道
        """
        if self._video_channel is not None and not self._frame_subscribed:
            self._video_channel.subscribe(self._on_video_frame)
            self._frame_subscribed = True
            logger.debug("[NanoTrack] 已订阅视频流")

    def _unsubscribe_video(self) -> None:
        """
        :brief 取消视频流订阅
        """
        if self._video_channel is not None and self._frame_subscribed:
            self._video_channel.unsubscribe(self._on_video_frame)
            self._frame_subscribed = False
            logger.debug("[NanoTrack] 已取消视频流订阅")

    def _on_video_frame(self, frame: np.ndarray) -> None:
        """
        :brief 视频帧回调，执行逐帧追踪
        :param frame: BGR 图像帧
        """
        with self._lock:
            if self._state == STATE_IDLE:
                return
            state = self._state

        try:
            h, w = frame.shape[:2]
            self._frame_width = w
            self._frame_height = h

            # 首帧：初始化追踪器
            with self._lock:
                if not self._tracker_initialized:
                    bbox = self._pending_init_bbox
                    self._tracker.init(frame, bbox)
                    self._tracker_initialized = True
                    logger.info(f"[NanoTrack] 追踪器已在帧上初始化, 分辨率: {w}x{h}")
                    return

            # 逐帧更新
            ok, box = self._tracker.update(frame)

            if ok and min(box) >= 0 and box[2] > 0 and box[3] > 0:
                self._on_tracking_success(box, w, h)
            else:
                self._on_tracking_failure()

        except Exception as e:
            logger.error(f"[NanoTrack] 帧处理异常: {e}")
            self.handle_error(e, fatal=False, error_code="E7004")

    def _on_tracking_success(self, box: Tuple, img_w: int, img_h: int) -> None:
        """
        :brief 追踪成功时的处理
        :param box: (x, y, w, h) 追踪框
        :param img_w: 图像宽度
        :param img_h: 图像高度
        """
        x, y, w, h = int(box[0]), int(box[1]), int(box[2]), int(box[3])

        # 归一化坐标
        norm_x = (x + w / 2.0) / img_w
        norm_y = (y + h / 2.0) / img_h
        norm_w = w / img_w
        norm_h = h / img_h

        with self._lock:
            self._current_bbox = (x, y, w, h)
            self._lost_count = 0
            self._frame_count += 1
            self._set_state(STATE_TRACKING)

        # 发布追踪结果事件
        self.eventBus.publish(
            TrackingResultEvent(
                source=self.module_name,
                target_type="nano",
                x=norm_x,
                y=norm_y,
                width=norm_w,
                height=norm_h,
                confidence=1.0,
                found=True,
            )
        )

        # PID 跟随控制
        if self._auto_follow:
            self._update_follow_control(x, y, w, h, img_w, img_h)

        self._update_state_store()

    def _on_tracking_failure(self) -> None:
        """
        :brief 追踪失败时的处理
        """
        with self._lock:
            self._lost_count += 1
            lost_count = self._lost_count
            self._set_state(STATE_LOST)

        if lost_count >= self._max_lost_frames:
            # 连续丢失超过阈值，判定目标丢失
            logger.warning(f"[NanoTrack] 目标连续丢失 {lost_count} 帧，停止追踪")

            self.eventBus.publish(
                TrackingLostEvent(
                    source=self.module_name,
                    target_type="nano",
                    reason=f"连续丢失 {lost_count} 帧",
                )
            )

            self._stop_tracking(reason=f"连续丢失 {lost_count} 帧")
        else:
            # 短暂丢失，停止运动但保持追踪状态
            if self._auto_follow:
                self.eventBus.publish(
                    ChassisMoveEvent(
                        source=self.module_name,
                        linear_speed=0.0,
                        angular_speed=0.0,
                    )
                )

            self._update_state_store()

    # ============ PID 控制 ============

    def _update_follow_control(self, x: int, y: int, w: int, h: int, img_w: int, img_h: int) -> None:
        """
        :brief 更新跟随控制输出
        :desc 使用 PID 控制器计算角速度（居中目标）和线速度（保持距离）
        :param x: 目标框左上角 x
        :param y: 目标框左上角 y
        :param w: 目标框宽度
        :param h: 目标框高度
        :param img_w: 图像宽度
        :param img_h: 图像高度
        """
        now = time.time()
        dt = now - self._last_control_time
        self._last_control_time = now
        if dt <= 0 or dt > 1.0:
            dt = 0.05

        center_x = x + w / 2.0
        img_center_x = img_w / 2.0

        # 角速度 PID：目标中心与图像中心的像素偏差
        angular_error = img_center_x - center_x
        if abs(angular_error) < self._angular_dead_zone:
            angular_error = 0.0
        angular_speed = self._angular_pid.compute(angular_error, dt)

        # 线速度 PID：基于目标面积占比估算距离
        target_area = (w * h) / (img_w * img_h)
        area_error = self._target_area_ratio - target_area
        linear_speed = self._linear_pid.compute(area_error, dt)

        # 速度限幅
        linear_speed = max(-self._max_linear_speed, min(self._max_linear_speed, linear_speed))
        angular_speed = max(-self._max_angular_speed, min(self._max_angular_speed, angular_speed))

        # 发布底盘控制指令
        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=linear_speed,
                angular_speed=angular_speed,
            )
        )

    # ============ 内部工具方法 ============

    def _apply_config(self, config: dict) -> None:
        """
        :brief 应用配置参数
        :param config: 配置字典
        """
        self._auto_follow = config.get("auto_follow", False)
        self._max_lost_frames = config.get("max_lost_frames", DEFAULT_MAX_LOST_FRAMES)
        self._max_linear_speed = config.get("max_linear_speed", DEFAULT_MAX_LINEAR_SPEED)
        self._max_angular_speed = config.get("max_angular_speed", DEFAULT_MAX_ANGULAR_SPEED)
        self._angular_dead_zone = config.get("angular_dead_zone", DEFAULT_ANGULAR_DEAD_ZONE)
        self._target_area_ratio = config.get("target_area_ratio", DEFAULT_TARGET_AREA_RATIO)

    def _resolve_model_paths(self, config: dict) -> None:
        """
        :brief 解析 ONNX 模型文件路径
        :param config: 配置字典
        """
        model_dir = config.get("model_dir", "")
        if not model_dir:
            model_dir = os.path.join(MODEL_PATH, "model_nanotrack")

        backbone = config.get("backbone_model", "nanotrack_backbone_sim.onnx")
        neckhead = config.get("neckhead_model", "nanotrack_head_sim.onnx")

        self._backbone_path = os.path.join(model_dir, backbone)
        self._neckhead_path = os.path.join(model_dir, neckhead)

        logger.info(f"[NanoTrack] 模型路径 backbone: {self._backbone_path}")
        logger.info(f"[NanoTrack] 模型路径 neckhead: {self._neckhead_path}")

        # 验证模型文件存在性
        self._model_available = True
        if not os.path.isfile(self._backbone_path):
            logger.error(f"[NanoTrack] 模型文件缺失: {self._backbone_path}")
            self._model_available = False
        if not os.path.isfile(self._neckhead_path):
            logger.error(f"[NanoTrack] 模型文件缺失: {self._neckhead_path}")
            self._model_available = False

        if not self._model_available:
            logger.warning("[NanoTrack] 模型文件不完整，追踪功能将不可用")

    def _init_tracker_params(self) -> None:
        """
        :brief 初始化 TrackerNano 参数对象
        """
        if not self._model_available:
            logger.warning("[NanoTrack] 模型不可用，跳过 TrackerNano 参数初始化")
            return

        self._tracker_params = cv2.TrackerNano_Params()
        self._tracker_params.backbone = self._backbone_path
        self._tracker_params.neckhead = self._neckhead_path

    def _init_pid_controllers(self, config: dict) -> None:
        """
        :brief 初始化 PID 控制器
        :param config: 配置字典
        """
        pid_cfg = config.get("pid", {})

        self._angular_pid = SimplePID(
            kp=pid_cfg.get("angular_kp", 0.003),
            ki=pid_cfg.get("angular_ki", 0.0),
            kd=pid_cfg.get("angular_kd", 0.0001),
            output_min=-self._max_angular_speed,
            output_max=self._max_angular_speed,
        )

        self._linear_pid = SimplePID(
            kp=pid_cfg.get("linear_kp", 0.002),
            ki=pid_cfg.get("linear_ki", 0.0),
            kd=pid_cfg.get("linear_kd", 0.0),
            output_min=-self._max_linear_speed,
            output_max=self._max_linear_speed,
        )

    def _reset_tracking_data(self) -> None:
        """
        :brief 重置追踪数据
        """
        self._current_bbox = None
        self._lost_count = 0
        self._frame_count = 0
        self._tracker_initialized = False
        self._pending_init_bbox = None
        if self._angular_pid:
            self._angular_pid.reset()
        if self._linear_pid:
            self._linear_pid.reset()

    def _set_state(self, new_state: str) -> None:
        """
        :brief 设置状态（需在锁内调用或初始化阶段调用）
        :param new_state: 新状态值
        """
        if self._state != new_state:
            logger.debug(f"[NanoTrack] 状态变更: {self._state} → {new_state}")
            self._state = new_state

    def _update_state_store(self) -> None:
        """
        :brief 更新 StateStore 中的追踪状态
        """
        with self._lock:
            state = self._state
            bbox = self._current_bbox
            lost_count = self._lost_count
            frame_count = self._frame_count

        self.stateStore.set(KEY_NANO_TRACKER_ACTIVE, state != STATE_IDLE)
        self.stateStore.set(KEY_NANO_TRACKER_STATE, state)
        self.stateStore.set(KEY_NANO_TRACKER_LOST_COUNT, lost_count)
        self.stateStore.set(KEY_NANO_TRACKER_FRAME_COUNT, frame_count)

        if bbox and self._frame_width > 0 and self._frame_height > 0:
            x, y, w, h = bbox
            self.stateStore.set(
                KEY_NANO_TRACKER_TARGET_X,
                (x + w / 2.0) / self._frame_width,
            )
            self.stateStore.set(
                KEY_NANO_TRACKER_TARGET_Y,
                (y + h / 2.0) / self._frame_height,
            )
            self.stateStore.set(
                KEY_NANO_TRACKER_TARGET_WIDTH,
                w / self._frame_width,
            )
            self.stateStore.set(
                KEY_NANO_TRACKER_TARGET_HEIGHT,
                h / self._frame_height,
            )
        else:
            self.stateStore.set(KEY_NANO_TRACKER_TARGET_X, 0.0)
            self.stateStore.set(KEY_NANO_TRACKER_TARGET_Y, 0.0)
            self.stateStore.set(KEY_NANO_TRACKER_TARGET_WIDTH, 0.0)
            self.stateStore.set(KEY_NANO_TRACKER_TARGET_HEIGHT, 0.0)
