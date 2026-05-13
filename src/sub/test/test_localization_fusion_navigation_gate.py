import sys
import math
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.localization import LocalizationPoseEvent
from core.pub.event.navigation import GoalPoseEvent, LidarScanEvent
from core.pub.states.localization import (
    KEY_LOCALIZATION_ACTIVE_MAP_ID,
    KEY_LOCALIZATION_CONFIDENCE,
    KEY_LOCALIZATION_MAP_ACCEPTED,
    KEY_LOCALIZATION_POSE_VALID,
    KEY_LOCALIZATION_POSE_X,
    KEY_LOCALIZATION_SCAN_MATCH_CONFIDENCE,
)
from core.pub.states.navigation import KEY_NAV_SLAM_MAP_READY, KEY_NAV_STATUS
from sub.controller.events import OdometryUpdateEvent, SensorDataEvent
from sub.perception_fusion.events import FusedSceneEvent
from sub.navigation.states import KEY_NAV_DYNAMIC_OBSTACLE_COUNT, KEY_NAV_LAST_FAILURE_REASON
from sub.localization_fusion import LocalizationFusion
from sub.navigation import NavigationModule


def _runtime():
    return EventBus(), StateStore(), DataBuffer(), StreamChannel(name="test")


def test_localization_fusion_publishes_valid_pose_only_after_map_gate_passes():
    bus, store, data_buffer, stream = _runtime()
    fusion = LocalizationFusion(bus, store, data_buffer, stream)
    observed = []
    bus.subscribe(LocalizationPoseEvent, observed.append)

    fusion.initialize(map_gate={"required": True, "accept_local_map_updates": False})
    bus.publish(SensorDataEvent(source="controller", imu=(0, 0, 1, 0, 0, 0.05)))
    bus.publish(LidarScanEvent(source="lidar", scan_points=[(i, 1.0, 100) for i in range(12)]))
    bus.publish(OdometryUpdateEvent(source="controller", x=1.0, y=2.0, yaw=0.3, linear_speed=0.1))
    assert store.get(KEY_LOCALIZATION_POSE_VALID) is False

    store.set(KEY_LOCALIZATION_MAP_ACCEPTED, True)
    store.set(KEY_LOCALIZATION_ACTIVE_MAP_ID, "map-active")
    bus.publish(OdometryUpdateEvent(source="controller", x=1.1, y=2.0, yaw=0.31, linear_speed=0.1))
    fusion.shutdown()

    assert store.get(KEY_LOCALIZATION_POSE_VALID) is True
    assert store.get(KEY_LOCALIZATION_CONFIDENCE) >= 0.55
    assert observed[-1].valid is True
    assert observed[-1].map_id == "map-active"


def test_localization_fusion_uses_scan_to_scan_delta_when_match_confidence_is_good():
    bus, store, data_buffer, stream = _runtime()
    fusion = LocalizationFusion(bus, store, data_buffer, stream)
    observed = []
    bus.subscribe(LocalizationPoseEvent, observed.append)

    store.set(KEY_LOCALIZATION_MAP_ACCEPTED, True)
    store.set(KEY_LOCALIZATION_ACTIVE_MAP_ID, "map-active")
    fusion.initialize(
        quality={"confidence_min": 0.55, "min_scan_points": 8},
        scan_matching={"enabled": True, "min_points": 8, "acceptance": 0.2, "pose_weight": 0.5},
    )
    base_points = [(2.0, -0.4), (2.0, 0.0), (2.0, 0.4), (2.5, -0.5), (2.5, 0.0), (2.5, 0.5), (3.0, -0.6), (3.0, 0.6)]
    bus.publish(SensorDataEvent(source="controller", imu=(0, 0, 1, 0, 0, 0.0)))
    bus.publish(OdometryUpdateEvent(source="controller", x=0.0, y=0.0, yaw=0.0, linear_speed=0.0))
    bus.publish(LidarScanEvent(source="lidar", scan_points=_polar_points(base_points)))
    shifted = [(x - 0.10, y) for x, y in base_points]
    bus.publish(LidarScanEvent(source="lidar", scan_points=_polar_points(shifted)))
    bus.publish(OdometryUpdateEvent(source="controller", x=0.06, y=0.0, yaw=0.0, linear_speed=0.1))
    fusion.shutdown()

    assert store.get(KEY_LOCALIZATION_SCAN_MATCH_CONFIDENCE) >= 0.2
    assert store.get(KEY_LOCALIZATION_POSE_X) > 0.06
    assert observed[-1].pose_source == "scan_match+odom"


def test_navigation_rejects_goal_without_accepted_map_even_when_pose_is_valid():
    bus, store, data_buffer, stream = _runtime()
    navigation = NavigationModule(bus, store, data_buffer, stream)
    navigation.initialize(
        localization_gate={
            "enabled": True,
            "use_fused_pose": True,
            "min_pose_confidence": 0.55,
            "require_accepted_map": True,
        }
    )
    try:
        store.set(KEY_LOCALIZATION_POSE_VALID, True)
        store.set(KEY_LOCALIZATION_CONFIDENCE, 0.9)
        store.set(KEY_LOCALIZATION_MAP_ACCEPTED, False)
        store.set(KEY_LOCALIZATION_ACTIVE_MAP_ID, "candidate-map")
        store.set(KEY_NAV_SLAM_MAP_READY, True)

        bus.publish(GoalPoseEvent(source="test", x=1.0, y=0.0, yaw=0.0))

        assert store.get(KEY_NAV_STATUS) == "FAILED"
    finally:
        navigation.shutdown()


def test_navigation_uses_dynamic_obstacles_and_reports_no_progress_reason():
    bus, store, data_buffer, stream = _runtime()
    navigation = NavigationModule(bus, store, data_buffer, stream)
    navigation.initialize(
        recovery={"enabled": False},
        dynamic_obstacles={"ttl_s": 5.0, "progress_timeout_s": 0.01, "min_progress_delta": 0.03},
    )
    try:
        bus.publish(
            FusedSceneEvent(
                source="perception_fusion",
                objects=[{"id": "obs-1", "object_type": "obstacle", "x": 0.5, "y": 0.0, "confidence": 0.9}],
            )
        )
        obstacles = navigation._get_nearby_obstacles(0.0, 0.0, radius=1.0)
        assert (0.5, 0.0) in obstacles
        assert store.get(KEY_NAV_DYNAMIC_OBSTACLE_COUNT) == 1

        assert navigation._record_progress(2.0) is True
        navigation._last_progress_time -= 1.0
        assert navigation._record_progress(2.0) is False
        navigation._handle_stuck("no_progress")
        assert store.get(KEY_NAV_LAST_FAILURE_REASON) == "no_progress"
    finally:
        navigation.shutdown()


def _polar_points(points):
    result = []
    for x, y in points:
        result.append((math.atan2(y, x), math.hypot(x, y), 100))
    return result
