'''
:brief 颜色目标追踪子模块
:desc
    基于 LAB 颜色空间的目标追踪，通过 PID 控制驱动底盘跟随目标。
    订阅视频流通道获取帧数据，检测目标颜色后计算偏差，
    通过 PID 输出线速度与角速度控制底盘运动。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional, TYPE_CHECKING

from core.init.submod import SubModule
from core.pub.event.vision import (
    TrackingStartEvent,
    TrackingStopEvent,
    TrackingResultEvent,
    TrackingLostEvent,
)
from core.pub.states.vision import (
    KEY_VISION_TRACKING_ACTIVE,
    KEY_VISION_TRACKING_TARGET_TYPE,
    KEY_VISION_TRACKING_TARGET_VALUE,
)
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent

from .states import (
    KEY_TRACKING_TARGET_COLOR,
    KEY_TRACKING_LOST_COUNT,
    KEY_TRACKING_TARGET_X,
    KEY_TRACKING_TARGET_Y,
    KEY_TRACKING_TARGET_AREA,
)
from .color_detector import ColorDetector

if TYPE_CHECKING:
    import numpy as np

logger = logging.getLogger(__name__)


class _PIDController:
    '''
    :brief 简易 PID 控制器
    '''

    def __init__(self, kp: float = 0.0, ki: float = 0.0, kd: float = 0.0):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self._integral: float = 0.0
        self._prev_error: float = 0.0
        self._last_time: float = 0.0

    def reset(self) -> None:
        self._integral = 0.0
        self._prev_error = 0.0
        self._last_time = 0.0

    def update(self, error: float) -> float:
        '''
        :brief 计算 PID 输出
        :param error: 当前误差
        :return: PID 控制量
        '''
        now = time.monotonic()
        dt = now - self._last_time if self._last_time > 0 else 0.033
        self._last_time = now

        self._integral += error * dt
        derivative = (error - self._prev_error) / dt if dt > 0 else 0.0
        self._prev_error = error

        return self.kp * error + self.ki * self._integral + self.kd * derivative


class ObjectTracker(SubModule):
    '''
    :brief 颜色目标追踪器
    :desc
        接收 TrackingStartEvent 启动追踪，订阅 video_stream 通道处理帧数据，
        通过颜色检测 + PID 计算底盘控制指令。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "object_tracking"

        self._tracking: bool = False
        self._target_color: str = ""
        self._color_detector: Optional[ColorDetector] = None
        self._pid_yaw: Optional[_PIDController] = None
        self._pid_dist: Optional[_PIDController] = None
        self._max_speed: float = 0.3
        self._lost_count: int = 0
        self._max_lost_count: int = 30
        self._video_channel = None
        self._last_process_time: float = 0.0

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        '''
        :brief 初始化目标追踪模块
        '''
        try:
            # 1. 加载配置
            config = self._load_config("object_tracking", kwargs)

            color_thresholds = config.get("color_thresholds", {})
            pid_cfg = config.get("pid", {})
            self._max_speed = config.get("max_speed", 0.3)
            self._max_lost_count = config.get("max_lost_count", 30)
            min_contour_area = config.get("min_contour_area", 100)
            blur_kernel_size = config.get("blur_kernel_size", 5)

            # 2. 初始化颜色检测器
            self._color_detector = ColorDetector(
                color_thresholds=color_thresholds,
                min_contour_area=min_contour_area,
                blur_kernel_size=blur_kernel_size,
            )

            # 3. 初始化 PID 控制器
            self._pid_yaw = _PIDController(
                kp=pid_cfg.get("yaw_kp", 0.006),
                ki=pid_cfg.get("yaw_ki", 0.0),
                kd=pid_cfg.get("yaw_kd", 0.0),
            )
            self._pid_dist = _PIDController(
                kp=pid_cfg.get("distance_kp", 0.002),
                ki=pid_cfg.get("distance_ki", 0.0),
                kd=pid_cfg.get("distance_kd", 0.0),
            )

            # 4. 获取视频流通道
            if self._main_controller:
                self._video_channel = self._main_controller.get_channel("video_stream")

            # 5. 初始化状态
            self.stateStore.set(KEY_VISION_TRACKING_ACTIVE, False)
            self.stateStore.set(KEY_TRACKING_TARGET_COLOR, "")
            self.stateStore.set(KEY_TRACKING_LOST_COUNT, 0)

            # 6. 订阅事件
            self.subscribe_events()

            self._initialized = True
            logger.info("[ObjectTracker] 初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True)

    def shutdown(self) -> None:
        '''
        :brief 关闭目标追踪模块
        '''
        self._stop_tracking()
        self.unsubscribe_events()
        self._initialized = False
        logger.info("[ObjectTracker] 已关闭")

    def restart(self, **kwargs) -> None:
        '''
        :brief 重启模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.subscribe(TrackingStopEvent, self._on_tracking_stop)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(TrackingStartEvent, self._on_tracking_start)
        self.eventBus.unsubscribe(TrackingStopEvent, self._on_tracking_stop)

    # ============ 事件处理 ============

    def _on_tracking_start(self, event: TrackingStartEvent) -> None:
        '''
        :brief 处理追踪启动事件
        '''
        if event.target_type != "color":
            return

        self._target_color = event.target_value
        self._lost_count = 0

        if self._pid_yaw:
            self._pid_yaw.reset()
        if self._pid_dist:
            self._pid_dist.reset()

        # 订阅视频流
        if self._video_channel and not self._tracking:
            self._video_channel.subscribe(self._process_frame)

        self._tracking = True
        self.stateStore.set(KEY_VISION_TRACKING_ACTIVE, True)
        self.stateStore.set(KEY_VISION_TRACKING_TARGET_TYPE, "color")
        self.stateStore.set(KEY_VISION_TRACKING_TARGET_VALUE, self._target_color)
        self.stateStore.set(KEY_TRACKING_TARGET_COLOR, self._target_color)

        logger.info(f"[ObjectTracker] 开始追踪颜色: {self._target_color}")

    def _on_tracking_stop(self, event: TrackingStopEvent) -> None:
        '''
        :brief 处理追踪停止事件
        '''
        if event.target_type != "color":
            return
        self._stop_tracking()

    def _stop_tracking(self) -> None:
        '''
        :brief 停止追踪并清理状态
        '''
        if self._tracking and self._video_channel:
            self._video_channel.unsubscribe(self._process_frame)

        self._tracking = False
        self._target_color = ""
        self._lost_count = 0

        self.stateStore.set(KEY_VISION_TRACKING_ACTIVE, False)
        self.stateStore.set(KEY_TRACKING_TARGET_COLOR, "")
        self.stateStore.set(KEY_TRACKING_LOST_COUNT, 0)

        # 停止底盘
        self.eventBus.publish(ChassisStopEvent(source=self.module_name))
        logger.info("[ObjectTracker] 追踪已停止")

    # ============ 帧处理 ============

    def _process_frame(self, frame: "np.ndarray") -> None:
        '''
        :brief 处理视频帧，执行颜色检测与 PID 控制
        :param frame: BGR 格式图像帧
        '''
        if not self._tracking or self._color_detector is None:
            return

        try:
            h, w = frame.shape[:2]

            result = self._color_detector.detect(frame, self._target_color)

            if result is not None:
                cx, cy, bw, bh = result
                self._lost_count = 0

                # 归一化坐标
                nx = cx / w
                ny = cy / h
                nw = bw / w
                nh = bh / h

                # 更新状态
                self.stateStore.set(KEY_TRACKING_TARGET_X, nx)
                self.stateStore.set(KEY_TRACKING_TARGET_Y, ny)
                self.stateStore.set(KEY_TRACKING_TARGET_AREA, nw * nh)
                self.stateStore.set(KEY_TRACKING_LOST_COUNT, 0)

                # PID 控制
                x_error = cx - w / 2  # 水平偏差（像素）
                y_error = cy - h / 2  # 纵向偏差（像素）

                angular_speed = 0.0
                linear_speed = 0.0

                if self._pid_yaw and abs(x_error) > 20:
                    angular_speed = self._pid_yaw.update(x_error)
                    angular_speed = max(-self._max_speed * 5, min(self._max_speed * 5, angular_speed))
                elif self._pid_yaw:
                    self._pid_yaw.reset()

                if self._pid_dist and abs(y_error) > 20:
                    linear_speed = self._pid_dist.update(y_error)
                    linear_speed = max(-self._max_speed, min(self._max_speed, linear_speed))
                elif self._pid_dist:
                    self._pid_dist.reset()

                # 发布底盘控制事件
                self.eventBus.publish(ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=linear_speed,
                    angular_speed=angular_speed,
                ))

                # 发布追踪结果事件
                self.eventBus.publish(TrackingResultEvent(
                    source=self.module_name,
                    target_type="color",
                    x=nx,
                    y=ny,
                    width=nw,
                    height=nh,
                    confidence=1.0,
                    found=True,
                ))

            else:
                # 未检测到目标
                self._lost_count += 1
                self.stateStore.set(KEY_TRACKING_LOST_COUNT, self._lost_count)

                # 发布未找到结果
                self.eventBus.publish(TrackingResultEvent(
                    source=self.module_name,
                    target_type="color",
                    found=False,
                ))

                if self._lost_count >= self._max_lost_count:
                    # 持续丢失，停止底盘并发布丢失事件
                    self.eventBus.publish(ChassisStopEvent(source=self.module_name))
                    self.eventBus.publish(TrackingLostEvent(
                        source=self.module_name,
                        target_type="color",
                        reason=f"连续 {self._lost_count} 帧未检测到目标",
                    ))
                    self._lost_count = 0

        except Exception as e:
            self.handle_error(e, fatal=False)
