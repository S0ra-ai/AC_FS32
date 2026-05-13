"""
:brief 自主探索子模块
:desc
    基于 SLAM 栅格地图选择前沿目标，驱动 navigation 前往未探索区域。
    探索失败时按配置收缩半径，完成后可返回起点并触发地图保存。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增前沿探索生命周期
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from core.init.submod import SubModule
from core.pub.event.localization import LocalizationPoseEvent
from core.pub.event.navigation import GoalPoseEvent, MapUpdateEvent, NavigationStatusEvent
from core.pub.states.localization import (
    KEY_LOCALIZATION_POSE_X,
    KEY_LOCALIZATION_POSE_Y,
    KEY_LOCALIZATION_POSE_YAW,
    KEY_LOCALIZATION_POSE_VALID,
)
from sub.logger import Logger
from sub.navigation import STATUS_FAILED, STATUS_REACHED
from sub.slam.events import SlamSaveMapEvent
from sub.slam.states import KEY_SLAM_MAP_DATA_ID

from .events import ExplorationStartEvent, ExplorationStatusEvent, ExplorationStopEvent
from .states import (
    KEY_EXPLORATION_FRONTIER_COUNT,
    KEY_EXPLORATION_RADIUS,
    KEY_EXPLORATION_REASON,
    KEY_EXPLORATION_STATUS,
    KEY_EXPLORATION_TARGET_X,
    KEY_EXPLORATION_TARGET_Y,
)

logger = Logger.get_logger("AutonomousExploration")

STATUS_IDLE = "idle"
STATUS_EXPLORING = "exploring"
STATUS_RETURNING = "returning"
STATUS_COMPLETED = "completed"
STATUS_FAILED_LOCAL = "failed"
STATUS_STOPPED = "stopped"


class AutonomousExploration(SubModule):
    """
    :brief 前沿探索模块
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "autonomous_exploration"
        self._frontier_stride = 3
        self._min_frontier_distance = 0.35
        self._goal_yaw = 0.0
        self._failure_shrink_ratio = 0.75
        self._min_radius_m = 1.0
        self._no_go_zones: List[Dict[str, Any]] = []
        self._active = False
        self._return_to_start = True
        self._save_on_complete = True
        self._map_name = ""
        self._radius_m = 4.0
        self._start_pose = (0.0, 0.0, 0.0)
        self._current_target: Optional[Tuple[float, float]] = None

    def initialize(self, **kwargs: Any) -> None:
        config = self._load_config(
            "autonomous_exploration",
            overrides=kwargs,
            defaults={
                "enabled": True,
                "frontier_stride": 3,
                "min_frontier_distance": 0.35,
                "goal_yaw": 0.0,
                "failure_shrink_ratio": 0.75,
                "min_radius_m": 1.0,
                "no_go_zones": [],
            },
        )
        self._frontier_stride = int(config.get("frontier_stride", 3))
        self._min_frontier_distance = float(config.get("min_frontier_distance", 0.35))
        self._goal_yaw = float(config.get("goal_yaw", 0.0))
        self._failure_shrink_ratio = float(config.get("failure_shrink_ratio", 0.75))
        self._min_radius_m = float(config.get("min_radius_m", 1.0))
        self._no_go_zones = list(config.get("no_go_zones", []))
        self.eventBus.subscribe(ExplorationStartEvent, self._on_start)
        self.eventBus.subscribe(ExplorationStopEvent, self._on_stop)
        self.eventBus.subscribe(NavigationStatusEvent, self._on_navigation_status)
        self.eventBus.subscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.subscribe(LocalizationPoseEvent, self._on_localization_pose)
        self._set_status(STATUS_IDLE)
        self._initialized = True

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.eventBus.unsubscribe(ExplorationStartEvent, self._on_start)
        self.eventBus.unsubscribe(ExplorationStopEvent, self._on_stop)
        self.eventBus.unsubscribe(NavigationStatusEvent, self._on_navigation_status)
        self.eventBus.unsubscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.unsubscribe(LocalizationPoseEvent, self._on_localization_pose)
        self._active = False
        self._set_status(STATUS_STOPPED, reason="shutdown")
        self._initialized = False

    def restart(self, **kwargs: Any) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def _on_start(self, event: ExplorationStartEvent) -> None:
        if not bool(self.stateStore.get(KEY_LOCALIZATION_POSE_VALID, False)):
            self._set_status(STATUS_FAILED_LOCAL, reason="localization_not_valid")
            return
        self._radius_m = event.max_radius_m
        self._return_to_start = event.return_to_start
        self._save_on_complete = event.save_on_complete
        self._map_name = event.map_name
        self._start_pose = (
            float(self.stateStore.get(KEY_LOCALIZATION_POSE_X, 0.0) or 0.0),
            float(self.stateStore.get(KEY_LOCALIZATION_POSE_Y, 0.0) or 0.0),
            float(self.stateStore.get(KEY_LOCALIZATION_POSE_YAW, 0.0) or 0.0),
        )
        self._active = True
        self._set_status(STATUS_EXPLORING)
        self._dispatch_next_frontier()

    def _on_stop(self, event: ExplorationStopEvent) -> None:
        self._active = False
        self._set_status(STATUS_STOPPED, reason=event.reason)

    def _on_localization_pose(self, event: LocalizationPoseEvent) -> None:
        if event.valid:
            self.stateStore.set(KEY_LOCALIZATION_POSE_X, event.x)
            self.stateStore.set(KEY_LOCALIZATION_POSE_Y, event.y)
            self.stateStore.set(KEY_LOCALIZATION_POSE_YAW, event.yaw)

    def _on_map_update(self, _event: MapUpdateEvent) -> None:
        if self._active and self.stateStore.get(KEY_EXPLORATION_STATUS) == STATUS_EXPLORING:
            if self._current_target is None:
                self._dispatch_next_frontier()

    def _on_navigation_status(self, event: NavigationStatusEvent) -> None:
        if not self._active:
            return
        status = self.stateStore.get(KEY_EXPLORATION_STATUS)
        if event.status == STATUS_REACHED and status == STATUS_EXPLORING:
            self._current_target = None
            self._dispatch_next_frontier()
        elif event.status == STATUS_REACHED and status == STATUS_RETURNING:
            self._complete_exploration()
        elif event.status == STATUS_FAILED:
            self._handle_navigation_failure(event.reason or "navigation_failed")

    def _dispatch_next_frontier(self) -> None:
        goal = self._select_frontier_goal()
        if goal is None:
            self._finish_frontiers()
            return
        self._current_target = goal
        self.stateStore.set(KEY_EXPLORATION_TARGET_X, goal[0])
        self.stateStore.set(KEY_EXPLORATION_TARGET_Y, goal[1])
        self.eventBus.publish(GoalPoseEvent(source=self.module_name, x=goal[0], y=goal[1], yaw=self._goal_yaw))
        self._publish_status(STATUS_EXPLORING, target=goal)

    def _finish_frontiers(self) -> None:
        self._active = False
        if self._return_to_start:
            self._active = True
            self._set_status(STATUS_RETURNING, reason="frontiers_exhausted")
            sx, sy, syaw = self._start_pose
            self.eventBus.publish(GoalPoseEvent(source=self.module_name, x=sx, y=sy, yaw=syaw))
            return
        self._complete_exploration()

    def _complete_exploration(self) -> None:
        self._active = False
        self._set_status(STATUS_COMPLETED)
        if self._save_on_complete:
            self.eventBus.publish(SlamSaveMapEvent(source=self.module_name, filename=self._map_name))

    def _handle_navigation_failure(self, reason: str) -> None:
        self._radius_m *= self._failure_shrink_ratio
        self.stateStore.set(KEY_EXPLORATION_RADIUS, self._radius_m)
        if self._radius_m < self._min_radius_m:
            self._active = False
            self._set_status(STATUS_FAILED_LOCAL, reason=reason)
            return
        self._current_target = None
        self._set_status(STATUS_EXPLORING, reason=f"shrunk_after:{reason}")
        self._dispatch_next_frontier()

    def _select_frontier_goal(self) -> Optional[Tuple[float, float]]:
        data_id = self.stateStore.get(KEY_SLAM_MAP_DATA_ID)
        if not data_id or not self.dataBuffer.exists(data_id):
            self._set_status(STATUS_FAILED_LOCAL, reason="map_not_available")
            return None
        grid = self.dataBuffer.get(data_id)
        metadata = self.dataBuffer.get_metadata(data_id)
        resolution = float(metadata.get("resolution", 0.05))
        origin = metadata.get("origin", [-5.0, -5.0])
        if not hasattr(grid, "shape"):
            self._set_status(STATUS_FAILED_LOCAL, reason="map_grid_invalid")
            return None
        robot = (
            float(self.stateStore.get(KEY_LOCALIZATION_POSE_X, 0.0) or 0.0),
            float(self.stateStore.get(KEY_LOCALIZATION_POSE_Y, 0.0) or 0.0),
        )
        frontiers = self._find_frontiers(grid, resolution, (float(origin[0]), float(origin[1])), robot)
        self.stateStore.set(KEY_EXPLORATION_FRONTIER_COUNT, len(frontiers))
        if not frontiers:
            return None
        frontiers.sort(key=lambda p: math.hypot(p[0] - robot[0], p[1] - robot[1]))
        return frontiers[0]

    def _find_frontiers(
        self,
        grid,
        resolution: float,
        origin: Tuple[float, float],
        robot: Tuple[float, float],
    ) -> List[Tuple[float, float]]:
        height, width = grid.shape
        frontiers: List[Tuple[float, float]] = []
        stride = max(1, self._frontier_stride)
        for y in range(1, height - 1, stride):
            for x in range(1, width - 1, stride):
                value = float(grid[y, x])
                if not self._is_unknown(value):
                    continue
                if not self._has_free_neighbor(grid, x, y):
                    continue
                wx = origin[0] + x * resolution
                wy = origin[1] + y * resolution
                if math.hypot(wx - robot[0], wy - robot[1]) < self._min_frontier_distance:
                    continue
                if math.hypot(wx - self._start_pose[0], wy - self._start_pose[1]) > self._radius_m:
                    continue
                if self._inside_no_go(wx, wy):
                    continue
                frontiers.append((wx, wy))
        return frontiers

    def _has_free_neighbor(self, grid, x: int, y: int) -> bool:
        for ny in range(y - 1, y + 2):
            for nx in range(x - 1, x + 2):
                if nx == x and ny == y:
                    continue
                if self._is_free(float(grid[ny, nx])):
                    return True
        return False

    def _inside_no_go(self, x: float, y: float) -> bool:
        for zone in self._no_go_zones:
            if zone.get("type") == "circle":
                cx = float(zone.get("x", 0.0))
                cy = float(zone.get("y", 0.0))
                radius = float(zone.get("radius", 0.0))
                if math.hypot(x - cx, y - cy) <= radius:
                    return True
            elif zone.get("type") == "rect":
                if float(zone.get("x_min", -math.inf)) <= x <= float(zone.get("x_max", math.inf)) and float(
                    zone.get("y_min", -math.inf)
                ) <= y <= float(zone.get("y_max", math.inf)):
                    return True
        return False

    def _is_unknown(self, value: float) -> bool:
        return abs(value) <= 0.05 or 0.45 <= value <= 0.55

    def _is_free(self, value: float) -> bool:
        return value < -0.05 or 0.05 < value < 0.45

    def _set_status(self, status: str, reason: str = "") -> None:
        self.stateStore.set(KEY_EXPLORATION_STATUS, status)
        self.stateStore.set(KEY_EXPLORATION_RADIUS, self._radius_m)
        self.stateStore.set(KEY_EXPLORATION_REASON, reason)
        self._publish_status(status, reason=reason)

    def _publish_status(
        self,
        status: str,
        target: Optional[Tuple[float, float]] = None,
        reason: str = "",
    ) -> None:
        tx, ty = (
            target
            if target is not None
            else (
                float(self.stateStore.get(KEY_EXPLORATION_TARGET_X, 0.0) or 0.0),
                float(self.stateStore.get(KEY_EXPLORATION_TARGET_Y, 0.0) or 0.0),
            )
        )
        self.eventBus.publish(
            ExplorationStatusEvent(
                source=self.module_name,
                status=status,
                target_x=tx,
                target_y=ty,
                frontier_count=int(self.stateStore.get(KEY_EXPLORATION_FRONTIER_COUNT, 0) or 0),
                radius_m=self._radius_m,
                reason=reason,
            )
        )


__all__ = [
    "AutonomousExploration",
    "ExplorationStartEvent",
    "ExplorationStopEvent",
    "ExplorationStatusEvent",
]
