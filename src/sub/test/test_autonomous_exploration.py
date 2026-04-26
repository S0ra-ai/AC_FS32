import sys
from pathlib import Path

import numpy as np

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.navigation import GoalPoseEvent, NavigationStatusEvent
from core.pub.states.localization import (
    KEY_LOCALIZATION_POSE_VALID,
    KEY_LOCALIZATION_POSE_X,
    KEY_LOCALIZATION_POSE_Y,
    KEY_LOCALIZATION_POSE_YAW,
)
from sub.autonomous_exploration import AutonomousExploration
from sub.autonomous_exploration.events import ExplorationStartEvent
from sub.autonomous_exploration.states import (
    KEY_EXPLORATION_FRONTIER_COUNT,
    KEY_EXPLORATION_REASON,
    KEY_EXPLORATION_STATUS,
)
from sub.navigation import STATUS_FAILED, STATUS_REACHED
from sub.slam.events import SlamSaveMapEvent
from sub.slam.states import KEY_SLAM_MAP_DATA_ID


def _module():
    bus = EventBus()
    store = StateStore()
    data_buffer = DataBuffer()
    module = AutonomousExploration(bus, store, data_buffer, StreamChannel(name="test"))
    return bus, store, data_buffer, module


def test_autonomous_exploration_dispatches_frontier_goal_and_filters_no_go_zone():
    bus, store, data_buffer, module = _module()
    goals = []
    bus.subscribe(GoalPoseEvent, goals.append)
    module.initialize(
        frontier_stride=1,
        min_frontier_distance=0.0,
        no_go_zones=[{"type": "circle", "x": 0.2, "y": 0.0, "radius": 0.05}],
    )
    try:
        grid = np.zeros((8, 8), dtype=float)
        grid[3:5, 1:3] = -0.4
        data_buffer.put("map-grid", grid, metadata={"resolution": 0.1, "origin": [0.0, -0.4]})
        store.set(KEY_SLAM_MAP_DATA_ID, "map-grid")
        store.set(KEY_LOCALIZATION_POSE_VALID, True)
        store.set(KEY_LOCALIZATION_POSE_X, 0.1)
        store.set(KEY_LOCALIZATION_POSE_Y, 0.0)
        store.set(KEY_LOCALIZATION_POSE_YAW, 0.0)

        bus.publish(ExplorationStartEvent(source="test", max_radius_m=2.0))

        assert store.get(KEY_EXPLORATION_STATUS) == "exploring"
        assert store.get(KEY_EXPLORATION_FRONTIER_COUNT) > 0
        assert goals
        assert ((goals[-1].x - 0.2) ** 2 + goals[-1].y ** 2) ** 0.5 > 0.05
    finally:
        module.shutdown()


def test_autonomous_exploration_returns_to_start_and_saves_when_frontiers_done():
    bus, store, data_buffer, module = _module()
    goals = []
    saves = []
    bus.subscribe(GoalPoseEvent, goals.append)
    bus.subscribe(SlamSaveMapEvent, saves.append)
    module.initialize(frontier_stride=1)
    try:
        grid = np.full((5, 5), -0.4, dtype=float)
        data_buffer.put("map-grid", grid, metadata={"resolution": 0.1, "origin": [0.0, 0.0]})
        store.set(KEY_SLAM_MAP_DATA_ID, "map-grid")
        store.set(KEY_LOCALIZATION_POSE_VALID, True)
        store.set(KEY_LOCALIZATION_POSE_X, 0.2)
        store.set(KEY_LOCALIZATION_POSE_Y, 0.2)
        store.set(KEY_LOCALIZATION_POSE_YAW, 0.1)

        bus.publish(ExplorationStartEvent(source="test", max_radius_m=1.0, map_name="field_map"))
        assert store.get(KEY_EXPLORATION_STATUS) == "returning"
        assert goals[-1].x == 0.2
        assert goals[-1].y == 0.2

        bus.publish(NavigationStatusEvent(source="navigation", status=STATUS_REACHED))
        assert store.get(KEY_EXPLORATION_STATUS) == "completed"
        assert saves[-1].filename == "field_map"
    finally:
        module.shutdown()


def test_autonomous_exploration_shrinks_radius_on_recoverable_navigation_failure():
    bus, store, data_buffer, module = _module()
    module.initialize(frontier_stride=1, min_frontier_distance=0.0, min_radius_m=0.5, failure_shrink_ratio=0.5)
    try:
        grid = np.zeros((8, 8), dtype=float)
        grid[3:5, 1:3] = -0.4
        data_buffer.put("map-grid", grid, metadata={"resolution": 0.1, "origin": [0.0, -0.4]})
        store.set(KEY_SLAM_MAP_DATA_ID, "map-grid")
        store.set(KEY_LOCALIZATION_POSE_VALID, True)
        store.set(KEY_LOCALIZATION_POSE_X, 0.1)
        store.set(KEY_LOCALIZATION_POSE_Y, 0.0)

        bus.publish(ExplorationStartEvent(source="test", max_radius_m=2.0))
        bus.publish(NavigationStatusEvent(source="navigation", status=STATUS_FAILED, reason="blocked"))

        assert module._radius_m == 1.0
        assert store.get(KEY_EXPLORATION_REASON) == "shrunk_after:blocked"
    finally:
        module.shutdown()
