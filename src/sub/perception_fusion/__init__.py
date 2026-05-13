"""
:brief 感知融合子模块
:desc 订阅 LiDAR、视觉检测、目标追踪、里程计等事件，
      将多传感器数据融合到统一的世界坐标系对象列表中。
      周期性发布 FusedSceneEvent，在新对象出现时发布 FusedObjectEvent。
      内部使用 FusionEngine 进行卡尔曼滤波和最近邻匹配，
      使用 ObstacleTracker 为障碍物分配一致 ID。

:author Hiwonder
:date 2025/01/15
:version 2.0.1
:history
    2.0.1 - 2026/03/21
        :brief 融合线程join后增加超时警告日志
    2.0.0 - 2025/01/15
        :brief 完整重构：SubModule 模式、多传感器融合、卡尔曼滤波
    1.0.0 - 2026/01/10
        :brief 初始版本（DynamicObstacleLayer 骨架）
"""

from __future__ import annotations

import math
import threading
import time
from typing import Any, Dict, Optional

from core.init.submod import SubModule
from sub.logger import Logger

# 公共事件
from core.pub.event.navigation import LidarScanEvent, ObstacleDetectedEvent
from core.pub.event.vision import (
    DetectionResultEvent,
    TrackingResultEvent,
    GestureDetectedEvent,
)
from sub.controller.events import OdometryUpdateEvent

# 模块内部事件
from .events import FusedObjectEvent, FusedSceneEvent

# 模块内部状态键
from .states import (
    KEY_FUSION_ACTIVE,
    KEY_FUSION_OBJECT_COUNT,
    KEY_FUSION_NEAREST_DISTANCE,
    KEY_FUSION_NEAREST_ANGLE,
    KEY_FUSION_RATE_ACTUAL,
    KEY_FUSION_ROBOT_X,
    KEY_FUSION_ROBOT_Y,
    KEY_FUSION_ROBOT_YAW,
)

# 融合核心
from .fusion_engine import FusionEngine, TrackedObject
from .obstacle_tracker import ObstacleTracker


class PerceptionFusion(SubModule):
    """
    :brief 感知融合子模块
    :desc
        整合 LiDAR、视觉检测、目标追踪数据。
        在后台守护线程中以固定频率运行融合循环，
        周期性发布融合场景事件。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "PerceptionFusion"
        self.logger = Logger.get_logger(self.module_name)

        # 运行控制
        self._running = False
        self._fusion_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        # 机器人位姿（由里程计更新）
        self._robot_x = 0.0
        self._robot_y = 0.0
        self._robot_yaw = 0.0

        # 融合引擎和障碍物跟踪器（在 initialize 中创建）
        self._engine: Optional[FusionEngine] = None
        self._obstacle_tracker: Optional[ObstacleTracker] = None

        # 配置参数（默认值）
        self._fusion_rate = 10.0  # Hz
        self._max_object_age = 2.0  # s

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化感知融合模块
        :param kwargs: 可覆盖配置文件中的参数
        """
        try:
            # 1. 加载配置
            config = self._load_config(
                "perception_fusion",
                overrides=kwargs,
                defaults={
                    "enabled": True,
                    "fusion_rate": 10,
                    "max_object_age": 2.0,
                    "match_distance_threshold": 0.5,
                    "camera": {
                        "fov_horizontal": 62.0,
                        "image_width": 640,
                        "image_height": 480,
                        "focal_length_px": 500.0,
                    },
                    "kalman": {
                        "process_noise": 0.1,
                        "measurement_noise": 0.3,
                    },
                },
            )

            self._fusion_rate = float(config.get("fusion_rate", 10))
            self._max_object_age = float(config.get("max_object_age", 2.0))
            match_thresh = float(config.get("match_distance_threshold", 0.5))

            cam_cfg = config.get("camera", {})
            kalman_cfg = config.get("kalman", {})

            # 2. 创建融合引擎
            self._engine = FusionEngine(
                match_distance_threshold=match_thresh,
                process_noise=float(kalman_cfg.get("process_noise", 0.1)),
                measurement_noise=float(kalman_cfg.get("measurement_noise", 0.3)),
                camera_fov_h=float(cam_cfg.get("fov_horizontal", 62.0)),
                image_width=int(cam_cfg.get("image_width", 640)),
                image_height=int(cam_cfg.get("image_height", 480)),
                focal_length_px=float(cam_cfg.get("focal_length_px", 500.0)),
            )

            # 3. 创建障碍物跟踪器
            self._obstacle_tracker = ObstacleTracker(
                match_threshold=match_thresh,
                max_age=self._max_object_age,
            )

            # 4. 初始化状态
            self.stateStore.set(KEY_FUSION_ACTIVE, False)
            self.stateStore.set(KEY_FUSION_OBJECT_COUNT, 0)
            self.stateStore.set(KEY_FUSION_NEAREST_DISTANCE, -1.0)
            self.stateStore.set(KEY_FUSION_NEAREST_ANGLE, 0.0)
            self.stateStore.set(KEY_FUSION_RATE_ACTUAL, 0.0)

            # 5. 订阅事件
            self.subscribe_events()

            # 6. 启动融合循环
            if config.get("enabled", True):
                self._start_fusion_loop()

            self._initialized = True
            self.logger.info("[Init] 感知融合模块初始化完成")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E6001")
            raise

    def shutdown(self) -> None:
        """
        :brief 关闭感知融合模块
        """
        if not self._initialized:
            return

        try:
            self._stop_fusion_loop()
            self.unsubscribe_events()

            if self._engine:
                self._engine.clear()
            if self._obstacle_tracker:
                self._obstacle_tracker.clear()

            self.stateStore.set(KEY_FUSION_ACTIVE, False)
            self._initialized = False
            self.logger.info("[Shutdown] 感知融合模块已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs) -> None:
        """
        :brief 重启感知融合模块
        """
        self.logger.info("[Restart] 正在重启感知融合模块...")
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        eb = self.eventBus
        eb.subscribe(LidarScanEvent, self._on_lidar_scan)
        eb.subscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        eb.subscribe(DetectionResultEvent, self._on_detection_result)
        eb.subscribe(TrackingResultEvent, self._on_tracking_result)
        eb.subscribe(OdometryUpdateEvent, self._on_odometry_update)

    def unsubscribe_events(self) -> None:
        eb = self.eventBus
        eb.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        eb.unsubscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        eb.unsubscribe(DetectionResultEvent, self._on_detection_result)
        eb.unsubscribe(TrackingResultEvent, self._on_tracking_result)
        eb.unsubscribe(OdometryUpdateEvent, self._on_odometry_update)

    # ============ 事件处理 ============

    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        """处理 LiDAR 扫描事件"""
        if not self._running or self._engine is None:
            return

        scan_points = event.scan_points
        if not scan_points:
            return

        try:
            with self._lock:
                self._engine.update_from_lidar(
                    scan_points,
                    self._robot_x,
                    self._robot_y,
                    self._robot_yaw,
                )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_obstacle_detected(self, event: ObstacleDetectedEvent) -> None:
        """处理障碍物检测事件"""
        if not self._running or self._obstacle_tracker is None:
            return

        try:
            distance = event.distance
            angle_deg = event.angle

            if distance <= 0:
                return

            angle_rad = math.radians(angle_deg) + self._robot_yaw
            wx = self._robot_x + distance * math.cos(angle_rad)
            wy = self._robot_y + distance * math.sin(angle_rad)

            with self._lock:
                self._obstacle_tracker.update([(wx, wy, 0.8)])
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_detection_result(self, event: DetectionResultEvent) -> None:
        """处理视觉检测结果事件"""
        if not self._running or self._engine is None:
            return

        detections = event.detections
        if not detections:
            return

        try:
            with self._lock:
                self._engine.update_from_vision(
                    detections,
                    self._robot_x,
                    self._robot_y,
                    self._robot_yaw,
                )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_tracking_result(self, event: TrackingResultEvent) -> None:
        """处理目标追踪结果事件"""
        if not self._running or self._engine is None:
            return

        if not event.found:
            return

        try:
            tracking_data = {
                "x": event.x,
                "y": event.y,
                "width": event.width,
                "height": event.height,
                "confidence": event.confidence,
                "target_type": event.target_type,
            }
            with self._lock:
                self._engine.update_from_tracking(
                    tracking_data,
                    self._robot_x,
                    self._robot_y,
                    self._robot_yaw,
                )
        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def _on_odometry_update(self, event: OdometryUpdateEvent) -> None:
        """处理里程计更新事件"""
        self._robot_x = event.x
        self._robot_y = event.y
        self._robot_yaw = event.yaw

        self.stateStore.set(KEY_FUSION_ROBOT_X, event.x)
        self.stateStore.set(KEY_FUSION_ROBOT_Y, event.y)
        self.stateStore.set(KEY_FUSION_ROBOT_YAW, event.yaw)

    # ============ 融合循环 ============

    def _start_fusion_loop(self) -> None:
        """启动后台融合循环线程"""
        with self._lock:
            if self._running:
                return
            self._running = True

        self.stateStore.set(KEY_FUSION_ACTIVE, True)

        self._fusion_thread = threading.Thread(
            target=self._fusion_loop,
            name="PerceptionFusion-Loop",
            daemon=True,
        )
        self._fusion_thread.start()
        self.logger.info(f"[Fusion] 融合循环已启动 (频率: {self._fusion_rate} Hz)")

    def _stop_fusion_loop(self) -> None:
        """停止后台融合循环线程"""
        with self._lock:
            self._running = False
        if self._fusion_thread and self._fusion_thread.is_alive():
            self._fusion_thread.join(timeout=2.0)
            if self._fusion_thread.is_alive():
                self.logger.warning("[Fusion] 融合线程未在超时内停止")
        self._fusion_thread = None
        self.stateStore.set(KEY_FUSION_ACTIVE, False)

    def _fusion_loop(self) -> None:
        """
        :brief 融合主循环
        :desc 以固定频率执行预测、清理和场景发布
        """
        interval = 1.0 / max(self._fusion_rate, 1.0)
        last_time = time.monotonic()

        while self._running:
            loop_start = time.monotonic()
            dt = loop_start - last_time
            last_time = loop_start

            try:
                with self._lock:
                    # 预测所有对象位置
                    if self._engine:
                        self._engine.predict(dt)
                        removed = self._engine.cleanup(self._max_object_age)

                    # 获取当前对象列表
                    objects = self._engine.get_objects() if self._engine else []

                # 更新状态
                self._update_states(objects)

                # 发布融合场景事件
                self._publish_scene(objects)

            except Exception as e:
                self.handle_error(e, fatal=False, error_code="E6002")

            # 精确定时
            elapsed = time.monotonic() - loop_start
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

            # 实际频率统计
            actual_dt = time.monotonic() - loop_start
            if actual_dt > 0:
                self.stateStore.set(KEY_FUSION_RATE_ACTUAL, round(1.0 / actual_dt, 1))

    # ============ 发布与状态 ============

    def _publish_scene(self, objects: list) -> None:
        """发布 FusedSceneEvent"""
        obj_dicts = []
        for obj in objects:
            obj_dicts.append(obj.to_dict())

            # 对高置信度新对象发布单独事件
            if obj.hit_count <= 2 and obj.confidence >= 0.5:
                self.eventBus.publish(
                    FusedObjectEvent(
                        source=self.module_name,
                        object_id=obj.id,
                        object_type=obj.object_type,
                        x=obj.x,
                        y=obj.y,
                        vx=obj.vx,
                        vy=obj.vy,
                        confidence=obj.confidence,
                    )
                )

        self.eventBus.publish(
            FusedSceneEvent(
                source=self.module_name,
                objects=obj_dicts,
                timestamp=time.monotonic(),
            )
        )

    def _update_states(self, objects: list) -> None:
        """更新 StateStore 中的融合状态"""
        count = len(objects)
        self.stateStore.set(KEY_FUSION_OBJECT_COUNT, count)

        if count == 0:
            self.stateStore.set(KEY_FUSION_NEAREST_DISTANCE, -1.0)
            self.stateStore.set(KEY_FUSION_NEAREST_ANGLE, 0.0)
            return

        # 计算最近障碍物
        min_dist = float("inf")
        min_angle = 0.0
        for obj in objects:
            dx = obj.x - self._robot_x
            dy = obj.y - self._robot_y
            dist = math.hypot(dx, dy)
            if dist < min_dist:
                min_dist = dist
                min_angle = math.atan2(dy, dx) - self._robot_yaw

        self.stateStore.set(KEY_FUSION_NEAREST_DISTANCE, round(min_dist, 3))
        self.stateStore.set(KEY_FUSION_NEAREST_ANGLE, round(min_angle, 3))
