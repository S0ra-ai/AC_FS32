import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from core.DataBuffer import DataBuffer
from core.EventBus import EventBus
from core.StateStore import StateStore
from core.StreamChannel import StreamChannel
from core.pub.event.hardware import VideoStreamControlEvent
from core.pub.event.localization import LocalizationPoseEvent
from core.pub.event.navigation import LidarScanEvent, MapUpdateEvent
from core.pub.event.runtime import RuntimeActionResultEvent, STATUS_SUCCEEDED
from core.pub.event.telemetry import (
    ActionSummaryTelemetryEvent,
    CameraStreamTelemetryEvent,
    LidarSummaryTelemetryEvent,
    MapSummaryTelemetryEvent,
    RobotBatteryTelemetryEvent,
    RobotImuTelemetryEvent,
    RobotPoseTelemetryEvent,
)
from core.pub.states.telemetry import (
    KEY_TELEMETRY_BATTERY,
    KEY_TELEMETRY_CAMERA,
    KEY_TELEMETRY_IMU,
    KEY_TELEMETRY_LAST_ACTION,
    KEY_TELEMETRY_LIDAR,
    KEY_TELEMETRY_MAP,
    KEY_TELEMETRY_POSE,
)
from sub.controller.events import OdometryUpdateEvent, SensorDataEvent
from sub.telemetry_bridge import TelemetryBridge


def test_telemetry_bridge_publishes_pose_battery_imu_camera_lidar_map_and_action_summaries():
    bus = EventBus()
    store = StateStore()
    bridge = TelemetryBridge(bus, store, DataBuffer(), StreamChannel(name="test"))
    observed = []
    for event_cls in (
        RobotPoseTelemetryEvent,
        RobotBatteryTelemetryEvent,
        RobotImuTelemetryEvent,
        CameraStreamTelemetryEvent,
        LidarSummaryTelemetryEvent,
        MapSummaryTelemetryEvent,
        ActionSummaryTelemetryEvent,
    ):
        bus.subscribe(event_cls, observed.append)

    bridge.initialize()
    bus.publish(OdometryUpdateEvent(source="controller", x=1.0, y=2.0, yaw=0.5, linear_speed=0.1, angular_speed=0.2))
    bus.publish(
        LocalizationPoseEvent(
            source="localization_fusion",
            x=1.2,
            y=2.1,
            yaw=0.6,
            linear_speed=0.1,
            angular_speed=0.2,
            confidence=0.9,
            valid=True,
        )
    )
    bus.publish(SensorDataEvent(source="controller", battery_mv=7400, imu=(0, 0, 1, 0.1, 0.2, 0.3)))
    bus.publish(VideoStreamControlEvent(source="camera", action="start", width=640, height=480, fps=10))
    bus.publish(LidarScanEvent(source="lidar", scan_points=[(0.0, 1.2, 100), (1.0, 0.8, 100)], scan_time=12.0))
    bus.publish(MapUpdateEvent(source="slam", map_id="map-1", resolution=0.05, width=10, height=20))
    bus.publish(
        RuntimeActionResultEvent(source="plan_executor", command_id="cmd-1", op="move.stop", status=STATUS_SUCCEEDED)
    )
    bridge.shutdown()

    assert store.get(KEY_TELEMETRY_POSE)["x"] == 1.2
    assert store.get(KEY_TELEMETRY_BATTERY)["voltage_mv"] == 7400
    assert store.get(KEY_TELEMETRY_IMU)["gz"] == 0.3
    assert store.get(KEY_TELEMETRY_CAMERA)["active"] is True
    assert store.get(KEY_TELEMETRY_LIDAR)["min_distance"] == 0.8
    assert store.get(KEY_TELEMETRY_MAP)["map_id"] == "map-1"
    assert store.get(KEY_TELEMETRY_LAST_ACTION)["op"] == "move.stop"
    assert {type(event).__name__ for event in observed} >= {
        "RobotPoseTelemetryEvent",
        "RobotBatteryTelemetryEvent",
        "RobotImuTelemetryEvent",
        "CameraStreamTelemetryEvent",
        "LidarSummaryTelemetryEvent",
        "MapSummaryTelemetryEvent",
        "ActionSummaryTelemetryEvent",
    }
