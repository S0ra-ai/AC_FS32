"""
:brief Normalized telemetry bridge.
:desc Converts existing low-rate robot events into shared telemetry summaries.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add normalized telemetry bridge
"""

from __future__ import annotations

from typing import Any, Dict

from core.init.submod import SubModule
from core.pub.event.hardware import VideoStreamControlEvent
from core.pub.event.localization import LocalizationPoseEvent
from core.pub.event.navigation import LidarScanEvent, MapUpdateEvent
from core.pub.event.runtime import RuntimeActionResultEvent
from core.pub.event.telemetry import (
    ActionSummaryTelemetryEvent,
    CameraStreamTelemetryEvent,
    ControlInputTelemetryEvent,
    LidarSummaryTelemetryEvent,
    MapSummaryTelemetryEvent,
    RobotBatteryTelemetryEvent,
    RobotHealthTelemetryEvent,
    RobotImuTelemetryEvent,
    RobotPoseTelemetryEvent,
)
from core.pub.states.system import KEY_SYSTEM_SIMULATION_MODE
from core.pub.states.telemetry import (
    KEY_TELEMETRY_BATTERY,
    KEY_TELEMETRY_CAMERA,
    KEY_TELEMETRY_HEALTH,
    KEY_TELEMETRY_IMU,
    KEY_TELEMETRY_LAST_ACTION,
    KEY_TELEMETRY_LAST_CONTROL,
    KEY_TELEMETRY_LIDAR,
    KEY_TELEMETRY_MAP,
    KEY_TELEMETRY_POSE,
)
from sub.controller.events import (
    ChassisMoveEvent,
    ChassisStatusEvent,
    ChassisStopEvent,
    OdometryUpdateEvent,
    SensorDataEvent,
)
from sub.logger import Logger

logger = Logger.get_logger("TelemetryBridge")


class TelemetryBridge(SubModule):
    """
    :brief Bridge existing robot events to normalized telemetry summaries.
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "telemetry_bridge"

    def initialize(self, **kwargs) -> None:
        self._load_config("telemetry_bridge", overrides=kwargs, defaults={"enabled": True})
        self.subscribe_events()
        self._initialized = True
        logger.info("[TelemetryBridge] initialized")

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.unsubscribe_events()
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.subscribe(LocalizationPoseEvent, self._on_localization_pose)
        self.eventBus.subscribe(SensorDataEvent, self._on_sensor_data)
        self.eventBus.subscribe(ChassisStatusEvent, self._on_chassis_status)
        self.eventBus.subscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.subscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.subscribe(VideoStreamControlEvent, self._on_video_control)
        self.eventBus.subscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.subscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.subscribe(RuntimeActionResultEvent, self._on_action_result)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.unsubscribe(LocalizationPoseEvent, self._on_localization_pose)
        self.eventBus.unsubscribe(SensorDataEvent, self._on_sensor_data)
        self.eventBus.unsubscribe(ChassisStatusEvent, self._on_chassis_status)
        self.eventBus.unsubscribe(ChassisMoveEvent, self._on_move)
        self.eventBus.unsubscribe(ChassisStopEvent, self._on_stop)
        self.eventBus.unsubscribe(VideoStreamControlEvent, self._on_video_control)
        self.eventBus.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.unsubscribe(MapUpdateEvent, self._on_map_update)
        self.eventBus.unsubscribe(RuntimeActionResultEvent, self._on_action_result)

    def _source_mode(self) -> str:
        return "sim" if self.stateStore.get(KEY_SYSTEM_SIMULATION_MODE, False) else "real"

    def _publish_and_store(self, key: str, event) -> None:
        data = _public_payload(event)
        self.stateStore.set(key, data)
        self.eventBus.publish(event)

    def _on_odometry(self, event: OdometryUpdateEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_POSE,
            RobotPoseTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                x=event.x,
                y=event.y,
                yaw=event.yaw,
                linear_speed=event.linear_speed,
                angular_speed=event.angular_speed,
            ),
        )

    def _on_localization_pose(self, event: LocalizationPoseEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_POSE,
            RobotPoseTelemetryEvent(
                source=self.module_name,
                source_mode=event.source_mode,
                causation_id=event.event_id,
                x=event.x,
                y=event.y,
                yaw=event.yaw,
                linear_speed=event.linear_speed,
                angular_speed=event.angular_speed,
                frame_id="map",
            ),
        )

    def _on_sensor_data(self, event: SensorDataEvent) -> None:
        if event.battery_mv is not None:
            self._publish_and_store(
                KEY_TELEMETRY_BATTERY,
                RobotBatteryTelemetryEvent(
                    source=self.module_name,
                    source_mode=self._source_mode(),
                    causation_id=event.event_id,
                    voltage_mv=int(event.battery_mv),
                    source_key="SensorDataEvent.battery_mv",
                ),
            )
        if event.imu is not None and len(event.imu) >= 6:
            ax, ay, az, gx, gy, gz = event.imu[:6]
            self._publish_and_store(
                KEY_TELEMETRY_IMU,
                RobotImuTelemetryEvent(
                    source=self.module_name,
                    source_mode=self._source_mode(),
                    causation_id=event.event_id,
                    ax=float(ax),
                    ay=float(ay),
                    az=float(az),
                    gx=float(gx),
                    gy=float(gy),
                    gz=float(gz),
                ),
            )

    def _on_chassis_status(self, event: ChassisStatusEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_HEALTH,
            RobotHealthTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                state=event.state,
                communication_ok=event.communication_ok,
                error_count=event.error_count,
                degraded=not event.communication_ok or event.error_count > 0,
                details={"linear_speed": event.linear_speed, "angular_speed": event.angular_speed},
            ),
        )

    def _on_move(self, event: ChassisMoveEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_LAST_CONTROL,
            ControlInputTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                source_owner=event.source,
                linear_speed=event.linear_speed,
                angular_speed=event.angular_speed,
            ),
        )

    def _on_stop(self, event: ChassisStopEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_LAST_CONTROL,
            ControlInputTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                source_owner=event.source,
                emergency=event.emergency,
            ),
        )

    def _on_video_control(self, event: VideoStreamControlEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_CAMERA,
            CameraStreamTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                active=event.action == "start",
                width=event.width,
                height=event.height,
                fps=event.fps,
                source_mode_label=self._source_mode(),
            ),
        )

    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        distances = [float(point[1]) for point in event.scan_points or [] if len(point) >= 2]
        self._publish_and_store(
            KEY_TELEMETRY_LIDAR,
            LidarSummaryTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                point_count=len(distances),
                min_distance=min(distances) if distances else 0.0,
                max_distance=max(distances) if distances else 0.0,
                scan_time=event.scan_time,
            ),
        )

    def _on_map_update(self, event: MapUpdateEvent) -> None:
        self._publish_and_store(
            KEY_TELEMETRY_MAP,
            MapSummaryTelemetryEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                causation_id=event.event_id,
                map_id=event.map_id,
                resolution=event.resolution,
                width=event.width,
                height=event.height,
            ),
        )

    def _on_action_result(self, event: RuntimeActionResultEvent) -> None:
        if event.source == self.module_name:
            return
        self._publish_and_store(
            KEY_TELEMETRY_LAST_ACTION,
            ActionSummaryTelemetryEvent(
                source=self.module_name,
                source_mode=event.source_mode,
                trace_id=event.trace_id,
                correlation_id=event.correlation_id,
                causation_id=event.event_id,
                command_id=event.command_id,
                op=event.op,
                status=event.status,
                message=event.message,
            ),
        )


def _public_payload(event) -> Dict[str, Any]:
    return {
        key: value
        for key, value in event.__dict__.items()
        if not key.startswith("_") and key not in {"event_id", "timestamp"}
    }


__all__ = ["TelemetryBridge"]
