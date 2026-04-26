'''
:brief 导航子模块
:desc
    提供全局路径规划（A*）和局部路径规划（DWA）的导航功能。
    订阅目标位姿、里程计和地图更新事件，运行控制循环发布底盘运动指令。
    支持导航恢复（后退、旋转、重试）和任务取消。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import math
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from core.init.submod import SubModule
from sub.logger import Logger

# 公共事件
from core.pub.event.navigation import (
    GoalPoseEvent,
    MapUpdateEvent,
    NavigationStatusEvent,
    ObstacleDetectedEvent,
)
from core.pub.event.localization import LocalizationPoseEvent
from sub.controller.events import ChassisMoveEvent, OdometryUpdateEvent
from sub.perception_fusion.events import FusedSceneEvent

# 公共状态键
from core.pub.states.navigation import (
    KEY_NAV_STATUS,
    KEY_NAV_GOAL_X,
    KEY_NAV_GOAL_Y,
    KEY_NAV_GOAL_YAW,
    KEY_NAV_SLAM_MAP_READY,
)
from core.pub.states.localization import (
    KEY_LOCALIZATION_ACTIVE_MAP_ID,
    KEY_LOCALIZATION_CONFIDENCE,
    KEY_LOCALIZATION_MAP_ACCEPTED,
    KEY_LOCALIZATION_POSE_VALID,
    KEY_LOCALIZATION_REASON,
)

# SLAM 状态键（用于获取地图数据）
from sub.slam.states import KEY_SLAM_MAP_DATA_ID

# 模块私有事件
from .events import NavigationCancelEvent, WaypointReachedEvent

# 模块私有状态键
from .states import (
    KEY_NAV_PATH_LENGTH,
    KEY_NAV_CURRENT_WAYPOINT,
    KEY_NAV_DISTANCE_REMAINING,
    KEY_NAV_RECOVERY_ATTEMPTS,
    KEY_NAV_CONTROL_RUNNING,
    KEY_NAV_POSE_X,
    KEY_NAV_POSE_Y,
    KEY_NAV_POSE_YAW,
    KEY_NAV_DYNAMIC_OBSTACLE_COUNT,
    KEY_NAV_LAST_FAILURE_REASON,
)

# 内部组件
from .path_planner import AStarPlanner
from .local_planner import DWAPlanner

# 导航状态常量
STATUS_IDLE = "IDLE"
STATUS_NAVIGATING = "NAVIGATING"
STATUS_REACHED = "REACHED"
STATUS_FAILED = "FAILED"

# 控制循环频率 (Hz)
_CONTROL_HZ = 15.0


class NavigationModule(SubModule):
    '''
    :brief 自主导航模块
    :desc
        接收目标位姿后执行全局路径规划（A*）+ 局部路径规划（DWA）。
        在控制循环中持续发布 ChassisMoveEvent 驱动底盘。
        支持导航取消和恢复行为（后退、旋转、重试）。
    '''

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "navigation"
        self.logger = Logger.get_logger("NavigationModule")

        # 规划器
        self._global_planner: Optional[AStarPlanner] = None
        self._local_planner: Optional[DWAPlanner] = None

        # 当前位姿
        self._pose_x: float = 0.0
        self._pose_y: float = 0.0
        self._pose_yaw: float = 0.0
        self._current_v: float = 0.0
        self._current_w: float = 0.0
        self._pose_lock = threading.Lock()

        # 地图数据
        self._map_data_id = "navigation.map_grid"
        self._map_resolution: float = 0.05
        self._map_origin: Tuple[float, float] = (-5.0, -5.0)
        self._map_lock = threading.Lock()
        self._inflation_radius: float = 0.2

        # 导航目标与路径
        self._goal: Optional[Tuple[float, float, float]] = None  # (x, y, yaw)
        self._global_path: Optional[List[Tuple[float, float]]] = None
        self._current_waypoint_idx: int = 0

        # 控制循环
        self._running = False
        self._nav_active = False
        self._control_thread: Optional[threading.Thread] = None
        self._nav_lock = threading.RLock()

        # 恢复行为
        self._recovery_enabled: bool = True
        self._max_recovery_attempts: int = 3
        self._backup_distance: float = 0.2
        self._rotate_angle: float = 1.57
        self._recovery_attempts: int = 0

        # 容差
        self._xy_tolerance: float = 0.1
        self._yaw_tolerance: float = 0.1

        # 航点前瞻距离
        self._lookahead_distance: float = 0.5

        # 定位/地图门禁
        self._localization_gate_enabled: bool = True
        self._require_accepted_map: bool = True
        self._min_pose_confidence: float = 0.55
        self._use_fused_pose: bool = True

        # 动态障碍物与卡滞检测
        self._dynamic_obstacles: Dict[str, Tuple[float, float, float]] = {}
        self._dynamic_obstacle_ttl_s: float = 1.5
        self._progress_timeout_s: float = 2.5
        self._min_progress_delta: float = 0.03
        self._last_distance_remaining: Optional[float] = None
        self._last_progress_time: float = 0.0

    # ============ 生命周期 ============

    def initialize(self, **kwargs: Any) -> None:
        '''
        :brief 初始化导航模块
        :param kwargs: 覆盖配置参数
        '''
        config = self._load_config("navigation", overrides=kwargs)

        # 全局规划器
        planner_cfg = config.get("planner", {})
        diagonal = planner_cfg.get("diagonal_movement", True)
        self._inflation_radius = planner_cfg.get("inflation_radius", 0.2)
        self._global_planner = AStarPlanner(diagonal_movement=diagonal)

        # 局部规划器
        local_cfg = config.get("local_planner", {})
        self._local_planner = DWAPlanner(local_cfg)

        # 容差
        tolerance_cfg = config.get("goal_tolerance", {})
        self._xy_tolerance = tolerance_cfg.get("xy", 0.1)
        self._yaw_tolerance = tolerance_cfg.get("yaw", 0.1)

        # 恢复行为
        recovery_cfg = config.get("recovery", {})
        self._recovery_enabled = recovery_cfg.get("enabled", True)
        self._max_recovery_attempts = recovery_cfg.get("max_attempts", 3)
        self._backup_distance = recovery_cfg.get("backup_distance", 0.2)
        self._rotate_angle = recovery_cfg.get("rotate_angle", 1.57)
        self._oscillation_threshold = recovery_cfg.get("oscillation_threshold", 0.1)
        self._recovery_heading_history: List[float] = []

        # 前瞻距离
        self._lookahead_distance = local_cfg.get("lookahead_distance", 0.5)

        localization_gate = config.get("localization_gate", {})
        self._localization_gate_enabled = localization_gate.get("enabled", True)
        self._require_accepted_map = localization_gate.get("require_accepted_map", True)
        self._min_pose_confidence = float(localization_gate.get("min_pose_confidence", 0.55))
        self._use_fused_pose = localization_gate.get("use_fused_pose", True)

        dynamic_cfg = config.get("dynamic_obstacles", {})
        self._dynamic_obstacle_ttl_s = float(dynamic_cfg.get("ttl_s", 1.5))
        self._progress_timeout_s = float(dynamic_cfg.get("progress_timeout_s", 2.5))
        self._min_progress_delta = float(dynamic_cfg.get("min_progress_delta", 0.03))

        # 订阅事件
        self.eventBus.subscribe(GoalPoseEvent, self._on_goal_pose)
        self.eventBus.subscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.subscribe(LocalizationPoseEvent, self._on_localization_pose)
        self.eventBus.subscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.subscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        self.eventBus.subscribe(FusedSceneEvent, self._on_fused_scene)
        self.eventBus.subscribe(NavigationCancelEvent, self._on_cancel)

        # 初始化状态
        self.stateStore.set(KEY_NAV_STATUS, STATUS_IDLE)
        self.stateStore.set(KEY_NAV_GOAL_X, 0.0)
        self.stateStore.set(KEY_NAV_GOAL_Y, 0.0)
        self.stateStore.set(KEY_NAV_GOAL_YAW, 0.0)
        self.stateStore.set(KEY_NAV_PATH_LENGTH, 0)
        self.stateStore.set(KEY_NAV_CURRENT_WAYPOINT, 0)
        self.stateStore.set(KEY_NAV_DISTANCE_REMAINING, 0.0)
        self.stateStore.set(KEY_NAV_RECOVERY_ATTEMPTS, 0)
        self.stateStore.set(KEY_NAV_CONTROL_RUNNING, False)
        self.stateStore.set(KEY_NAV_DYNAMIC_OBSTACLE_COUNT, 0)
        self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, "")

        # 启动控制循环线程
        self._running = True
        self._control_thread = threading.Thread(
            target=self._control_loop,
            daemon=True,
            name="nav-control-loop",
        )
        self._control_thread.start()
        self.stateStore.set(KEY_NAV_CONTROL_RUNNING, True)

        self._initialized = True
        self.logger.info("[Init] 导航模块初始化完成")

    def shutdown(self) -> None:
        '''
        :brief 关闭导航模块
        '''
        self._running = False
        self._nav_active = False

        # 等待控制循环线程退出
        if self._control_thread is not None and self._control_thread.is_alive():
            self._control_thread.join(timeout=5.0)
        self._control_thread = None

        # 停止底盘
        self._send_stop()

        # 取消订阅事件
        self.eventBus.unsubscribe(GoalPoseEvent, self._on_goal_pose)
        self.eventBus.unsubscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.unsubscribe(LocalizationPoseEvent, self._on_localization_pose)
        self.eventBus.unsubscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.unsubscribe(ObstacleDetectedEvent, self._on_obstacle_detected)
        self.eventBus.unsubscribe(FusedSceneEvent, self._on_fused_scene)
        self.eventBus.unsubscribe(NavigationCancelEvent, self._on_cancel)

        # 更新状态
        self.stateStore.set(KEY_NAV_STATUS, STATUS_IDLE)
        self.stateStore.set(KEY_NAV_CONTROL_RUNNING, False)

        # 释放 DataBuffer
        if self.dataBuffer.exists(self._map_data_id):
            self.dataBuffer.release(self._map_data_id)

        self._initialized = False
        self.logger.info("[Shutdown] 导航模块已关闭")

    def restart(self, **kwargs: Any) -> None:
        '''
        :brief 重启导航模块
        '''
        self._save_config_to_store()
        self.shutdown()
        saved_config = self._load_config_from_store()
        saved_config.update(kwargs)
        self.initialize(**saved_config)

    # ============ 事件处理 ============

    def _on_goal_pose(self, event: GoalPoseEvent) -> None:
        '''
        :brief 接收导航目标
        '''
        with self._nav_lock:
            # 取消当前导航任务
            if self._nav_active:
                self.logger.info("[Nav] 接收到新目标，取消当前任务")
                self._nav_active = False
                self._send_stop()

            self._goal = (event.x, event.y, event.yaw)
            self._recovery_attempts = 0
            self._recovery_heading_history = []

            self.stateStore.set(KEY_NAV_GOAL_X, event.x)
            self.stateStore.set(KEY_NAV_GOAL_Y, event.y)
            self.stateStore.set(KEY_NAV_GOAL_YAW, event.yaw)

            self.logger.info(
                f"[Nav] 收到目标: ({event.x:.2f}, {event.y:.2f}, "
                f"yaw={event.yaw:.2f})"
            )

            ready, reason = self._navigation_preconditions()
            if not ready:
                self.logger.warning(f"[Nav] 导航前置条件未满足: {reason}")
                self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, reason)
                self._set_status(STATUS_FAILED)
                self.eventBus.publish(NavigationStatusEvent(
                    source="navigation",
                    status=STATUS_FAILED,
                    distance_remaining=0.0,
                    reason=reason,
                ))
                return

            # 尝试规划路径
            if not self._plan_path():
                self.logger.warning("[Nav] 初始路径规划失败")
                self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, "plan_failed")
                self._set_status(STATUS_FAILED)
                return

            self._nav_active = True
            self._last_distance_remaining = None
            self._last_progress_time = time.monotonic()
            self._set_status(STATUS_NAVIGATING)
            self.stateStore.set(KEY_NAV_RECOVERY_ATTEMPTS, 0)

    def _on_odometry(self, event: OdometryUpdateEvent) -> None:
        '''
        :brief 更新当前位姿
        '''
        if self._use_fused_pose and self.stateStore.get(KEY_LOCALIZATION_POSE_VALID, False):
            with self._pose_lock:
                self._current_v = event.linear_speed
                self._current_w = event.angular_speed
            return

        with self._pose_lock:
            self._pose_x = event.x
            self._pose_y = event.y
            self._pose_yaw = event.yaw
            self._current_v = event.linear_speed
            self._current_w = event.angular_speed

        self.stateStore.set(KEY_NAV_POSE_X, event.x)
        self.stateStore.set(KEY_NAV_POSE_Y, event.y)
        self.stateStore.set(KEY_NAV_POSE_YAW, event.yaw)

    def _on_localization_pose(self, event: LocalizationPoseEvent) -> None:
        '''
        :brief 使用融合定位位姿更新导航当前位姿
        '''
        if not self._use_fused_pose:
            return
        with self._pose_lock:
            self._pose_x = event.x
            self._pose_y = event.y
            self._pose_yaw = event.yaw
            self._current_v = event.linear_speed
            self._current_w = event.angular_speed

        self.stateStore.set(KEY_NAV_POSE_X, event.x)
        self.stateStore.set(KEY_NAV_POSE_Y, event.y)
        self.stateStore.set(KEY_NAV_POSE_YAW, event.yaw)

    def _on_map_update(self, event: MapUpdateEvent) -> None:
        '''
        :brief 更新地图数据
        '''
        # 从 DataBuffer 获取栅格数据
        data_id = self.stateStore.get(KEY_SLAM_MAP_DATA_ID)
        if data_id is None:
            return

        try:
            grid_data = self.dataBuffer.get(data_id)
        except (KeyError, RuntimeError):
            return

        if grid_data is None:
            return

        # 将 log-odds 转换为概率
        prob_grid = 1.0 - 1.0 / (1.0 + np.exp(grid_data))

        # 从事件中获取地图参数
        metadata = self.dataBuffer.get_metadata(data_id)
        resolution = metadata.get("resolution", event.resolution)
        origin = metadata.get("origin", [-5.0, -5.0])

        with self._map_lock:
            if self.dataBuffer.exists(self._map_data_id):
                self.dataBuffer.release(self._map_data_id)
            self.dataBuffer.put(self._map_data_id, prob_grid, metadata={"source": self.module_name, "format": "numpy"})
            self._map_resolution = resolution
            self._map_origin = (origin[0], origin[1])

        self.logger.debug(
            f"[Map] 地图已更新: {event.width}x{event.height}, "
            f"分辨率={resolution:.3f}"
        )

    def _on_obstacle_detected(self, event: ObstacleDetectedEvent) -> None:
        '''
        :brief 将 LiDAR 反应式障碍物转为导航临时约束
        '''
        if event.distance <= 0:
            return
        with self._pose_lock:
            px, py, pyaw = self._pose_x, self._pose_y, self._pose_yaw
        angle = pyaw + math.radians(event.angle)
        x = px + event.distance * math.cos(angle)
        y = py + event.distance * math.sin(angle)
        self._dynamic_obstacles["lidar_nearest"] = (x, y, time.monotonic() + self._dynamic_obstacle_ttl_s)
        self._prune_dynamic_obstacles()

    def _on_fused_scene(self, event: FusedSceneEvent) -> None:
        '''
        :brief 接收感知融合对象，维护动态障碍物层
        '''
        now = time.monotonic()
        for index, obj in enumerate(event.objects or []):
            if obj.get("object_type") not in {"obstacle", "person", "object"}:
                continue
            confidence = float(obj.get("confidence", 0.0) or 0.0)
            if confidence < 0.35:
                continue
            object_id = str(obj.get("id") or obj.get("object_id") or f"fused_{index}")
            self._dynamic_obstacles[object_id] = (
                float(obj.get("x", 0.0)),
                float(obj.get("y", 0.0)),
                now + self._dynamic_obstacle_ttl_s,
            )
        self._prune_dynamic_obstacles()

    def _on_cancel(self, event: NavigationCancelEvent) -> None:
        '''
        :brief 取消当前导航任务
        '''
        with self._nav_lock:
            if self._nav_active:
                self._nav_active = False
                self._send_stop()
                self._set_status(STATUS_IDLE)
                self.logger.info(
                    f"[Nav] 导航已取消: {event.reason or '用户取消'}"
                )

    def _navigation_preconditions(self) -> Tuple[bool, str]:
        '''
        :brief 检查导航前定位质量和地图激活门禁
        '''
        if not self._localization_gate_enabled:
            return True, ""
        pose_valid = bool(self.stateStore.get(KEY_LOCALIZATION_POSE_VALID, False))
        confidence = float(self.stateStore.get(KEY_LOCALIZATION_CONFIDENCE, 0.0) or 0.0)
        if not pose_valid or confidence < self._min_pose_confidence:
            reason = self.stateStore.get(KEY_LOCALIZATION_REASON, "pose_not_valid")
            return False, f"pose_not_valid:{reason}"
        if self._require_accepted_map and not bool(self.stateStore.get(KEY_LOCALIZATION_MAP_ACCEPTED, False)):
            map_id = self.stateStore.get(KEY_LOCALIZATION_ACTIVE_MAP_ID, "")
            return False, f"map_not_accepted:{map_id}"
        if not bool(self.stateStore.get(KEY_NAV_SLAM_MAP_READY, False)):
            return False, "map_not_ready"
        return True, ""

    def _prune_dynamic_obstacles(self) -> None:
        now = time.monotonic()
        expired = [key for key, value in self._dynamic_obstacles.items() if value[2] < now]
        for key in expired:
            del self._dynamic_obstacles[key]
        self.stateStore.set(KEY_NAV_DYNAMIC_OBSTACLE_COUNT, len(self._dynamic_obstacles))

    # ============ 控制循环 ============

    def _control_loop(self) -> None:
        '''
        :brief 导航控制循环主函数
        :desc 以固定频率执行局部规划和运动指令发布
        '''
        period = 1.0 / _CONTROL_HZ

        while self._running:
            loop_start = time.monotonic()

            if self._nav_active:
                self._navigation_step()

            # 保持固定频率
            elapsed = time.monotonic() - loop_start
            sleep_time = period - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _navigation_step(self) -> None:
        '''
        :brief 单步导航控制
        '''
        ready, reason = self._navigation_preconditions()
        if not ready:
            self.logger.warning(f"[Nav] 导航中止，前置条件失效: {reason}")
            self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, reason)
            self._send_stop()
            self._set_status(STATUS_FAILED)
            with self._nav_lock:
                self._nav_active = False
            self.eventBus.publish(NavigationStatusEvent(
                source="navigation",
                status=STATUS_FAILED,
                distance_remaining=self.stateStore.get(KEY_NAV_DISTANCE_REMAINING, 0.0),
                reason=reason,
            ))
            return

        with self._pose_lock:
            px, py, pyaw = self._pose_x, self._pose_y, self._pose_yaw
            cv, cw = self._current_v, self._current_w

        if self._goal is None or self._global_path is None:
            return

        goal_x, goal_y, goal_yaw = self._goal

        # 检查是否到达目标
        dist_to_goal = math.hypot(goal_x - px, goal_y - py)
        self.stateStore.set(KEY_NAV_DISTANCE_REMAINING, dist_to_goal)
        if not self._record_progress(dist_to_goal):
            self._handle_stuck("no_progress")
            return

        if dist_to_goal < self._xy_tolerance:
            # 检查航向角
            yaw_err = abs(goal_yaw - pyaw) % (2.0 * math.pi)
            if yaw_err > math.pi:
                yaw_err = 2.0 * math.pi - yaw_err

            if yaw_err < self._yaw_tolerance:
                self._on_goal_reached()
                return
            else:
                # 原地旋转对齐航向
                yaw_diff = goal_yaw - pyaw
                yaw_diff = math.atan2(math.sin(yaw_diff), math.cos(yaw_diff))
                angular_cmd = max(-1.0, min(1.0, yaw_diff * 2.0))
                self._send_velocity(0.0, angular_cmd)
                return

        # 选择当前追踪的航点
        local_goal = self._get_lookahead_point(px, py)
        if local_goal is None:
            local_goal = (goal_x, goal_y)

        # 收集附近障碍物
        obstacles = self._get_nearby_obstacles(px, py)

        # DWA 局部规划
        v, w = self._local_planner.compute_velocity(
            (px, py, pyaw), local_goal, obstacles, cv, cw
        )

        # 检测是否卡住（速度持续为零）
        if abs(v) < 0.01 and abs(w) < 0.01 and dist_to_goal > self._xy_tolerance:
            self._handle_stuck("local_planner_zero_velocity")
            return

        self._send_velocity(v, w)

        # 定期发布导航状态
        progress = 0.0
        if self._global_path and len(self._global_path) > 1:
            progress = self._current_waypoint_idx / (len(self._global_path) - 1)
        self.eventBus.publish(
            NavigationStatusEvent(
                source="navigation",
                status=STATUS_NAVIGATING,
                distance_remaining=dist_to_goal,
                progress=progress,
                recovery_attempts=self._recovery_attempts,
            )
        )

    # ============ 路径规划 ============

    def _plan_path(self) -> bool:
        '''
        :brief 执行全局路径规划
        :return: 是否规划成功
        '''
        if self._global_planner is None or self._goal is None:
            return False

        with self._map_lock:
            grid = self.dataBuffer.get(self._map_data_id) if self.dataBuffer.exists(self._map_data_id) else None
            resolution = self._map_resolution
            origin = self._map_origin

        if grid is None:
            self.logger.warning("[Plan] 无可用地图数据")
            return False

        with self._pose_lock:
            start = (self._pose_x, self._pose_y)

        goal = (self._goal[0], self._goal[1])

        # 膨胀障碍物
        inflated = AStarPlanner.inflate_obstacles(
            grid, self._inflation_radius, resolution
        )

        # A* 规划
        path = self._global_planner.plan(start, goal, inflated, resolution, origin)

        if path is None or len(path) < 2:
            self.logger.warning("[Plan] A* 未找到可行路径")
            return False

        with self._nav_lock:
            self._global_path = path
            self._current_waypoint_idx = 1  # 跳过起点

        self.stateStore.set(KEY_NAV_PATH_LENGTH, len(path))
        self.stateStore.set(KEY_NAV_CURRENT_WAYPOINT, 1)
        self.logger.info(f"[Plan] 路径规划成功，共 {len(path)} 个航点")
        return True

    def _get_lookahead_point(
        self, px: float, py: float
    ) -> Optional[Tuple[float, float]]:
        '''
        :brief 获取前瞻目标点
        :desc 沿路径寻找距离当前位置最近的前方航点
        '''
        if self._global_path is None:
            return None

        path = self._global_path
        n = len(path)

        # 更新当前航点索引
        while self._current_waypoint_idx < n - 1:
            wp = path[self._current_waypoint_idx]
            dist = math.hypot(wp[0] - px, wp[1] - py)
            if dist < self._xy_tolerance:
                # 到达当前航点
                self.eventBus.publish(
                    WaypointReachedEvent(
                        source="navigation",
                        waypoint_index=self._current_waypoint_idx,
                        total_waypoints=n,
                        x=wp[0],
                        y=wp[1],
                    )
                )
                self._current_waypoint_idx += 1
                self.stateStore.set(
                    KEY_NAV_CURRENT_WAYPOINT, self._current_waypoint_idx
                )
            else:
                break

        # 寻找前瞻点
        for i in range(self._current_waypoint_idx, n):
            wp = path[i]
            dist = math.hypot(wp[0] - px, wp[1] - py)
            if dist >= self._lookahead_distance:
                return wp

        # 返回最后一个航点
        if self._current_waypoint_idx < n:
            return path[-1]

        return None

    def _get_nearby_obstacles(
        self, px: float, py: float, radius: float = 2.0
    ) -> List[Tuple[float, float]]:
        '''
        :brief 从地图中提取机器人附近的障碍物坐标
        :param px: 机器人 X (m)
        :param py: 机器人 Y (m)
        :param radius: 搜索半径 (m)
        :return: 障碍物世界坐标列表
        '''
        with self._map_lock:
            grid = self.dataBuffer.get(self._map_data_id) if self.dataBuffer.exists(self._map_data_id) else None
            resolution = self._map_resolution
            origin = self._map_origin

        if grid is None:
            self._prune_dynamic_obstacles()
            return [
                (ox, oy)
                for ox, oy, _expires_at in self._dynamic_obstacles.values()
                if math.hypot(ox - px, oy - py) <= radius
            ]

        height, width = grid.shape
        obstacles: List[Tuple[float, float]] = []

        # 机器人在栅格中的位置
        cx = int(round((px - origin[0]) / resolution))
        cy = int(round((py - origin[1]) / resolution))
        r_cells = int(math.ceil(radius / resolution))

        y_start = max(0, cy - r_cells)
        y_end = min(height, cy + r_cells + 1)
        x_start = max(0, cx - r_cells)
        x_end = min(width, cx + r_cells + 1)

        # 对范围内的栅格进行降采样（每隔 2 格取一个）以减少计算量
        step = max(1, r_cells // 10)
        for gy in range(y_start, y_end, step):
            for gx in range(x_start, x_end, step):
                if grid[gy, gx] > 0.7:
                    wx = gx * resolution + origin[0]
                    wy = gy * resolution + origin[1]
                    obstacles.append((wx, wy))

        self._prune_dynamic_obstacles()
        for ox, oy, _expires_at in self._dynamic_obstacles.values():
            if math.hypot(ox - px, oy - py) <= radius:
                obstacles.append((ox, oy))

        return obstacles

    # ============ 恢复行为 ============

    def _record_progress(self, dist_to_goal: float) -> bool:
        '''
        :brief 记录导航进展，判断是否长时间无进展
        '''
        now = time.monotonic()
        if self._last_distance_remaining is None:
            self._last_distance_remaining = dist_to_goal
            self._last_progress_time = now
            return True
        if self._last_distance_remaining - dist_to_goal >= self._min_progress_delta:
            self._last_distance_remaining = dist_to_goal
            self._last_progress_time = now
            return True
        if now - self._last_progress_time >= self._progress_timeout_s:
            return False
        return True

    def _handle_stuck(self, reason: str = "stuck") -> None:
        '''
        :brief 检测到卡住时执行恢复行为
        :desc
            根据 stuck 原因分类采取不同恢复策略：
            - no_progress: 后退→旋转→重规划
            - local_planner_zero_velocity: 后退→旋转→重规划
            - oscillation_heading: 直接旋转→重规划（不做后退）
            后退前检查后方障碍，如有障碍则跳过后退直接旋转。
            超过最大恢复次数后写入具体失败原因并终止导航。
        '''
        if not self._recovery_enabled:
            self.logger.warning("[Recovery] 恢复行为已禁用，导航失败")
            self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, reason)
            self._nav_active = False
            self._send_stop()
            self._set_status(STATUS_FAILED)
            return

        self._recovery_attempts += 1
        self.stateStore.set(KEY_NAV_RECOVERY_ATTEMPTS, self._recovery_attempts)

        # 振荡检测：连续恢复后 heading 变化过小
        effective_reason = reason
        if self._recovery_attempts >= 3:
            effective_reason = self._classify_stuck_reason(reason)

        if self._recovery_attempts > self._max_recovery_attempts:
            failure_detail = f"recovery_exhausted:{effective_reason}"
            self.logger.warning(
                f"[Recovery] 恢复尝试次数已达上限 ({self._max_recovery_attempts})，"
                f"导航失败: {failure_detail}"
            )
            self.stateStore.set(KEY_NAV_LAST_FAILURE_REASON, failure_detail)
            self._nav_active = False
            self._send_stop()
            self._set_status(STATUS_FAILED)
            return

        self.logger.info(
            f"[Recovery] 执行恢复行为 ({effective_reason}) "
            f"(第 {self._recovery_attempts}/{self._max_recovery_attempts} 次)"
        )

        # 决定是否执行后退
        should_backup = effective_reason != "oscillation_heading"
        if should_backup:
            should_backup = self._check_backup_safety()

        if should_backup:
            self._execute_timed_motion(-0.1, 0.0, self._backup_distance / 0.1)

        # 旋转
        rotate_time = self._rotate_angle / 0.5
        self._execute_timed_motion(0.0, 0.5, rotate_time)

        # 重新规划
        if self._plan_path():
            self.logger.info("[Recovery] 重新规划成功")
            self._last_distance_remaining = None
            self._last_progress_time = time.monotonic()
        else:
            self.logger.warning("[Recovery] 重新规划失败")
            self._nav_active = False
            self._send_stop()
            self._set_status(STATUS_FAILED)

    def _classify_stuck_reason(self, original_reason: str) -> str:
        '''
        :brief 对 stuck 原因进行细化分类
        :desc 当连续恢复次数 >= 3 时检测是否为航向振荡
        :param original_reason: 原始 stuck 原因
        :return 分类后的原因字符串
        '''
        with self._pose_lock:
            current_yaw = self._pose_yaw

        if not hasattr(self, '_recovery_heading_history'):
            self._recovery_heading_history: List[float] = []

        self._recovery_heading_history.append(current_yaw)

        if len(self._recovery_heading_history) > 5:
            self._recovery_heading_history = self._recovery_heading_history[-5:]

        if len(self._recovery_heading_history) >= 3:
            recent = self._recovery_heading_history[-3:]
            heading_changes = []
            for i in range(1, len(recent)):
                delta = abs(recent[i] - recent[i - 1])
                if delta > math.pi:
                    delta = 2.0 * math.pi - delta
                heading_changes.append(delta)
            threshold = getattr(self, '_oscillation_threshold', 0.1)
            if all(change < threshold for change in heading_changes):
                return "oscillation_heading"

        return original_reason

    def _check_backup_safety(self) -> bool:
        '''
        :brief 检查后方是否安全可以后退
        :desc 调用 _get_nearby_obstacles 检查后方半米区域是否有障碍物
        :return True 表示后方安全可后退，False 表示有障碍应跳过后退
        '''
        with self._pose_lock:
            px, py, pyaw = self._pose_x, self._pose_y, self._pose_yaw

        # 后方检查点：在机器人背后 0.3m 处
        check_x = px - 0.3 * math.cos(pyaw)
        check_y = py - 0.3 * math.sin(pyaw)

        obstacles = self._get_nearby_obstacles(check_x, check_y, radius=0.3)
        if obstacles:
            self.logger.warning(
                f"[Recovery] 后方检测到 {len(obstacles)} 个障碍物，跳过后退"
            )
            return False
        return True

    def _execute_timed_motion(
        self, linear: float, angular: float, duration: float
    ) -> None:
        '''
        :brief 执行定时运动（阻塞）
        '''
        self._send_velocity(linear, angular)
        start = time.monotonic()
        while (time.monotonic() - start) < duration and self._running:
            time.sleep(0.05)
        self._send_stop()

    # ============ 运动指令 ============

    def _send_velocity(self, linear: float, angular: float) -> None:
        '''
        :brief 发布底盘运动指令
        '''
        self.eventBus.publish(
            ChassisMoveEvent(
                source="navigation",
                linear_speed=linear,
                angular_speed=angular,
            )
        )

    def _send_stop(self) -> None:
        '''
        :brief 发布停止指令
        '''
        self.eventBus.publish(
            ChassisMoveEvent(
                source="navigation",
                linear_speed=0.0,
                angular_speed=0.0,
            )
        )

    # ============ 状态管理 ============

    def _set_status(self, status: str) -> None:
        '''
        :brief 更新导航状态并发布事件
        '''
        self.stateStore.set(KEY_NAV_STATUS, status)
        dist = self.stateStore.get(KEY_NAV_DISTANCE_REMAINING, 0.0)
        self.eventBus.publish(
            NavigationStatusEvent(
                source="navigation",
                status=status,
                distance_remaining=dist,
                recovery_attempts=self._recovery_attempts,
                reason=self.stateStore.get(KEY_NAV_LAST_FAILURE_REASON, "") if status == STATUS_FAILED else "",
            )
        )

    def _on_goal_reached(self) -> None:
        '''
        :brief 到达目标的处理
        '''
        self._nav_active = False
        self._send_stop()
        self._set_status(STATUS_REACHED)
        self.stateStore.set(KEY_NAV_DISTANCE_REMAINING, 0.0)
        self.logger.info("[Nav] 已到达目标位置")
