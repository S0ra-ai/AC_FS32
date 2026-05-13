"""
:brief LiDAR 控制器子模块
:desc
    基于 LiDAR 扫描数据实现避障、跟随和巡逻三种工作模式。
    通过 PID 控制器生成底盘运动指令，发布 ChassisMoveEvent 驱动底盘。

    工作模式:
        MODE_DISABLED  (0) — 停止处理，不输出指令
        MODE_AVOIDANCE (1) — 前方障碍物检测并绕行
        MODE_FOLLOWING (2) — 跟踪最近目标保持设定距离
        MODE_PATROL    (3) — 自主巡逻，遇障碍物自动避开

    参考: bak/src/app/app/lidar_controller.py

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import math
import threading
import time
from typing import Any, Dict, List, Optional

from core.init.submod import SubModule
from core.hal.base import ScanPoint

from sub.controller.events import ChassisMoveEvent, ChassisStopEvent
from core.pub.event.navigation import (
    ObstacleDetectedEvent,
    ObstacleClearedEvent,
)
from core.pub.states.navigation import (
    KEY_NAV_LIDAR_SCANNING,
    KEY_NAV_LIDAR_MODE,
    KEY_NAV_OBSTACLE_DETECTED,
    KEY_NAV_OBSTACLE_DISTANCE,
)

from .events import LidarModeChangeEvent, LidarStatusEvent
from .states import (
    KEY_LIDAR_MODE,
    KEY_LIDAR_RUNNING,
    KEY_LIDAR_NEAREST_DISTANCE,
    KEY_LIDAR_NEAREST_ANGLE,
    KEY_LIDAR_OBSTACLE_PRESENT,
)
from core.utils.pid_controller import PIDController
from .scan_processor import ScanProcessor
from sub.logger import Logger

logger = Logger.get_logger("LidarController")


class LidarController(SubModule):
    """
    :brief LiDAR 控制器
    :desc
        订阅 LiDAR 扫描数据流，根据当前模式执行避障/跟随/巡逻算法，
        通过 EventBus 发布底盘运动指令 (ChassisMoveEvent)。
    """

    # 工作模式常量
    MODE_DISABLED = 0
    MODE_AVOIDANCE = 1
    MODE_FOLLOWING = 2
    MODE_PATROL = 3

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "lidar_controller"

        # HAL 设备
        self._lidar = None

        # 工作模式
        self._mode: int = self.MODE_DISABLED

        # PID 控制器
        self._pid_yaw: Optional[PIDController] = None
        self._pid_dist: Optional[PIDController] = None

        # 配置参数
        self._scan_angle: float = 240.0
        self._avoidance_threshold: float = 0.6
        self._avoidance_speed: float = 0.2
        self._follow_target_distance: float = 0.5
        self._follow_speed: float = 0.2
        self._patrol_speed: float = 0.15
        self._scan_interval: float = 0.02
        self._max_output: float = 0.35

        # 运行时状态
        self._last_scan_time: float = 0.0
        self._obstacle_present: bool = False
        self._lock = threading.Lock()

    # ============ 生命周期 ============

    def initialize(self, **kwargs) -> None:
        """
        :brief 初始化 LiDAR 控制器
        """
        try:
            # 1. 加载配置
            config = self._load_config(
                "lidar_controller",
                overrides=kwargs,
                defaults=self._default_config(),
            )
            self._apply_config(config)
            self._current_config = config

            # 2. 初始化 PID 控制器
            pid_cfg = config.get("pid", {})
            self._pid_yaw = PIDController(
                kp=pid_cfg.get("yaw_kp", 1.6),
                ki=pid_cfg.get("yaw_ki", 0.0),
                kd=pid_cfg.get("yaw_kd", 0.16),
            )
            self._pid_dist = PIDController(
                kp=pid_cfg.get("distance_kp", 1.7),
                ki=pid_cfg.get("distance_ki", 0.0),
                kd=pid_cfg.get("distance_kd", 0.16),
            )

            # 3. 获取 LiDAR HAL 设备
            self._lidar = self.get_hal_device("lidar")
            if self._lidar is None:
                logger.warning("LiDAR 设备不可用，控制器功能受限")
            else:
                # 订阅 LiDAR 扫描数据
                self._lidar.subscribe(self._on_scan_data)
                if not self._lidar.is_open:
                    if self._lidar.open():
                        self._lidar.start_scan()
                    else:
                        logger.error("无法打开 LiDAR 设备")
                else:
                    self._lidar.start_scan()

            # 4. 初始化状态
            self._init_states()

            # 5. 订阅事件
            self.subscribe_events()

            # 6. 自动启用模式
            initial_mode = config.get("mode", self.MODE_DISABLED)
            if initial_mode != self.MODE_DISABLED:
                self._set_mode(initial_mode)

            self._initialized = True
            logger.info(f"LiDAR 控制器初始化完成 (mode={self._mode}, threshold={self._avoidance_threshold}m)")

        except Exception as e:
            self.handle_error(e, fatal=True, error_code="E2007")
            raise

    def shutdown(self) -> None:
        """
        :brief 关闭 LiDAR 控制器
        """
        if not self._initialized:
            return

        try:
            # 停止模式
            self._set_mode(self.MODE_DISABLED)

            # 取消订阅 LiDAR
            if self._lidar is not None:
                self._lidar.unsubscribe(self._on_scan_data)

            # 取消事件订阅
            self.unsubscribe_events()

            # 更新状态
            self.stateStore.set(KEY_LIDAR_RUNNING, False)
            self.stateStore.set(KEY_NAV_LIDAR_SCANNING, False)

            self._initialized = False
            logger.info("LiDAR 控制器已关闭")

        except Exception as e:
            self.handle_error(e, fatal=False, error_code="E6002")

    def restart(self, **kwargs) -> None:
        """
        :brief 重启 LiDAR 控制器
        """
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    # ============ 事件订阅 ============

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(LidarModeChangeEvent, self._on_mode_change)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(LidarModeChangeEvent, self._on_mode_change)

    # ============ 配置 ============

    @staticmethod
    def _default_config() -> Dict[str, Any]:
        return {
            "enabled": True,
            "auto_start": False,
            "mode": 0,
            "modes": {
                "obstacle_avoidance": {
                    "threshold": 0.6,
                    "speed": 0.2,
                    "scan_angle": 240,
                },
                "following": {
                    "target_distance": 0.5,
                    "speed": 0.2,
                },
                "patrol": {
                    "speed": 0.15,
                    "radius": 1.0,
                },
            },
            "pid": {
                "yaw_kp": 1.6,
                "yaw_ki": 0.0,
                "yaw_kd": 0.16,
                "distance_kp": 1.7,
                "distance_ki": 0.0,
                "distance_kd": 0.16,
            },
            "scan_interval": 0.02,
        }

    def _apply_config(self, config: Dict[str, Any]) -> None:
        """
        :brief 从配置字典提取参数
        """
        modes = config.get("modes", {})

        avoidance = modes.get("obstacle_avoidance", {})
        self._avoidance_threshold = avoidance.get("threshold", 0.6)
        self._avoidance_speed = avoidance.get("speed", 0.2)
        self._scan_angle = avoidance.get("scan_angle", 240)

        following = modes.get("following", {})
        self._follow_target_distance = following.get("target_distance", 0.5)
        self._follow_speed = following.get("speed", 0.2)

        patrol = modes.get("patrol", {})
        self._patrol_speed = patrol.get("speed", 0.15)

        self._scan_interval = config.get("scan_interval", 0.02)

    def _init_states(self) -> None:
        """
        :brief 初始化状态存储
        """
        self.stateStore.set(KEY_LIDAR_MODE, self.MODE_DISABLED)
        self.stateStore.set(KEY_LIDAR_RUNNING, True)
        self.stateStore.set(KEY_LIDAR_NEAREST_DISTANCE, 0.0)
        self.stateStore.set(KEY_LIDAR_NEAREST_ANGLE, 0.0)
        self.stateStore.set(KEY_LIDAR_OBSTACLE_PRESENT, False)
        self.stateStore.set(KEY_NAV_LIDAR_SCANNING, True)
        self.stateStore.set(KEY_NAV_LIDAR_MODE, self.MODE_DISABLED)
        self.stateStore.set(KEY_NAV_OBSTACLE_DETECTED, False)

    # ============ 模式管理 ============

    def _set_mode(self, mode: int) -> None:
        """
        :brief 设置工作模式
        """
        with self._lock:
            old_mode = self._mode
            self._mode = mode

        # 重置 PID
        if self._pid_yaw:
            self._pid_yaw.reset()
        if self._pid_dist:
            self._pid_dist.reset()

        # 切换到禁用模式时停止底盘
        if mode == self.MODE_DISABLED and old_mode != self.MODE_DISABLED:
            self.eventBus.publish(ChassisStopEvent(source=self.module_name))

        # 更新状态
        self.stateStore.set(KEY_LIDAR_MODE, mode)
        self.stateStore.set(KEY_NAV_LIDAR_MODE, mode)

        logger.info(f"LiDAR 模式切换: {old_mode} → {mode}")

    def _on_mode_change(self, event: LidarModeChangeEvent) -> None:
        """处理模式切换事件"""
        if not self._initialized:
            return
        self._set_mode(event.mode)

    # ============ 扫描数据处理 ============

    def _on_scan_data(self, scan_data: List[ScanPoint]) -> None:
        """
        :brief LiDAR 扫描回调
        :param scan_data: 一圈完整的扫描点列表
        """
        if self._lidar is None or not self._initialized:
            return

        # 节流：按 scan_interval 控制处理频率
        now = time.time()
        with self._lock:
            if now - self._last_scan_time < self._scan_interval:
                return
            self._last_scan_time = now

        with self._lock:
            mode = self._mode

        if mode == self.MODE_DISABLED:
            return

        try:
            self._process_scan(scan_data, mode)
        except Exception as e:
            logger.error(f"扫描处理异常: {e}")
            self.handle_error(e, fatal=False, error_code="E6002")

    def _process_scan(self, scan_data: List[ScanPoint], mode: int) -> None:
        """
        :brief 根据模式分发扫描数据
        """
        # 过滤无效点
        valid_scan = ScanProcessor.filter_valid(scan_data)
        if not valid_scan:
            return

        # 更新最近障碍物信息
        nearest = ScanProcessor.find_nearest(valid_scan)
        if nearest:
            self.stateStore.set(KEY_LIDAR_NEAREST_DISTANCE, nearest.distance_m)
            self.stateStore.set(KEY_LIDAR_NEAREST_ANGLE, nearest.angle_deg)

        # 发布状态事件
        self.eventBus.publish(
            LidarStatusEvent(
                source=self.module_name,
                mode=mode,
                nearest_distance=nearest.distance_m if nearest else 0.0,
                nearest_angle=nearest.angle_deg if nearest else 0.0,
            )
        )

        # 分发到具体模式处理器
        if mode == self.MODE_AVOIDANCE:
            self._handle_avoidance(valid_scan, nearest)
        elif mode == self.MODE_FOLLOWING:
            self._handle_following(valid_scan, nearest)
        elif mode == self.MODE_PATROL:
            self._handle_patrol(valid_scan, nearest)

    # ============ 模式处理器 ============

    def _handle_avoidance(
        self,
        scan_data: List[ScanPoint],
        nearest: Optional[ScanPoint],
    ) -> None:
        """
        :brief 避障模式
        :desc
            1. 提取前方扇区 (±scan_angle/2) 的扫描数据
            2. 检测最近障碍物
            3. 距离低于阈值时，PID 控制转向避开
            4. 发布 ChassisMoveEvent 和障碍物事件
        """
        # 前方扇区角度范围 (以 0° 为正前方)
        half_angle = self._scan_angle / 2.0
        front_scan = ScanProcessor.filter_by_angle(
            scan_data, 360.0 - half_angle, 360.0
        ) + ScanProcessor.filter_by_angle(scan_data, 0.0, half_angle)

        front_nearest = ScanProcessor.find_nearest(front_scan)

        if front_nearest is None or front_nearest.distance_m > self._avoidance_threshold:
            # 前方安全，直行
            if self._obstacle_present:
                self._obstacle_present = False
                self.stateStore.set(KEY_LIDAR_OBSTACLE_PRESENT, False)
                self.stateStore.set(KEY_NAV_OBSTACLE_DETECTED, False)
                self.eventBus.publish(ObstacleClearedEvent(source=self.module_name))

            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=self._avoidance_speed,
                    angular_speed=0.0,
                )
            )
            return

        # 检测到障碍物
        if not self._obstacle_present:
            self._obstacle_present = True
            self.stateStore.set(KEY_LIDAR_OBSTACLE_PRESENT, True)
            self.stateStore.set(KEY_NAV_OBSTACLE_DETECTED, True)
            self.stateStore.set(KEY_NAV_OBSTACLE_DISTANCE, front_nearest.distance_m)
            self.eventBus.publish(
                ObstacleDetectedEvent(
                    source=self.module_name,
                    distance=front_nearest.distance_m,
                    angle=front_nearest.angle_deg,
                )
            )

        # 寻找安全方向
        clear_angle = ScanProcessor.find_clear_direction(scan_data, self._avoidance_threshold)

        # 计算偏航误差：将安全方向映射为角速度指令
        # 安全方向在 0-360°，转换为 [-180, 180] 的偏差
        yaw_error = clear_angle
        if yaw_error > 180.0:
            yaw_error -= 360.0
        yaw_error_rad = math.radians(yaw_error)

        # 距离误差：希望保持在阈值以外
        dist_error = self._avoidance_threshold - front_nearest.distance_m

        dt = self._scan_interval if self._scan_interval > 0 else 0.02

        angular_output = self._pid_yaw.compute(yaw_error_rad, dt)
        linear_output = self._pid_dist.compute(-dist_error, dt)

        # 限幅
        angular_output = max(-self._max_output, min(self._max_output, angular_output))
        linear_output = max(0.0, min(self._avoidance_speed, linear_output))

        # 太近时减速甚至后退
        if front_nearest.distance_m < self._avoidance_threshold * 0.4:
            linear_output = -0.1

        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=linear_output,
                angular_speed=angular_output,
            )
        )

    def _handle_following(
        self,
        scan_data: List[ScanPoint],
        nearest: Optional[ScanPoint],
    ) -> None:
        """
        :brief 跟随模式
        :desc
            1. 找到最近目标
            2. PID 控制距离保持在 target_distance
            3. PID 控制偏航角使机器人面向目标
        """
        if nearest is None:
            # 无目标，停止
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=0.0,
                    angular_speed=0.0,
                )
            )
            return

        # 偏航误差：目标方位角转为 [-180, 180]
        yaw_error = nearest.angle_deg
        if yaw_error > 180.0:
            yaw_error -= 360.0
        yaw_error_rad = math.radians(yaw_error)

        # 距离误差：当前距离 - 目标距离
        dist_error = nearest.distance_m - self._follow_target_distance

        dt = self._scan_interval if self._scan_interval > 0 else 0.02

        angular_output = self._pid_yaw.compute(yaw_error_rad, dt)
        linear_output = self._pid_dist.compute(dist_error, dt)

        # 限幅
        angular_output = max(-self._max_output, min(self._max_output, angular_output))
        linear_output = max(-self._follow_speed, min(self._follow_speed, linear_output))

        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=linear_output,
                angular_speed=angular_output,
            )
        )

    def _handle_patrol(
        self,
        scan_data: List[ScanPoint],
        nearest: Optional[ScanPoint],
    ) -> None:
        """
        :brief 巡逻模式
        :desc
            1. 以 patrol_speed 匀速前进
            2. 各方向检测障碍物
            3. 遇到障碍物时转向避开
        """
        # 检测前方是否有障碍物
        half_angle = 60.0  # 巡逻时检测前方 ±60°
        front_scan = ScanProcessor.filter_by_angle(
            scan_data, 360.0 - half_angle, 360.0
        ) + ScanProcessor.filter_by_angle(scan_data, 0.0, half_angle)

        front_nearest = ScanProcessor.find_nearest(front_scan)

        if front_nearest is None or front_nearest.distance_m > self._avoidance_threshold:
            # 前方安全，直行
            self.eventBus.publish(
                ChassisMoveEvent(
                    source=self.module_name,
                    linear_speed=self._patrol_speed,
                    angular_speed=0.0,
                )
            )
            return

        # 前方有障碍物，寻找安全方向并转向
        clear_angle = ScanProcessor.find_clear_direction(scan_data, self._avoidance_threshold)
        yaw_error = clear_angle
        if yaw_error > 180.0:
            yaw_error -= 360.0
        yaw_error_rad = math.radians(yaw_error)

        dt = self._scan_interval if self._scan_interval > 0 else 0.02
        angular_output = self._pid_yaw.compute(yaw_error_rad, dt)
        angular_output = max(-self._max_output, min(self._max_output, angular_output))

        # 减速转弯
        self.eventBus.publish(
            ChassisMoveEvent(
                source=self.module_name,
                linear_speed=self._patrol_speed * 0.3,
                angular_speed=angular_output,
            )
        )


# 导出
__all__ = [
    "LidarController",
    "LidarModeChangeEvent",
    "LidarStatusEvent",
]
