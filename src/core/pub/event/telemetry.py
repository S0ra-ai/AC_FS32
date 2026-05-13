"""
:brief Normalized robot telemetry events.
:desc Low-rate summaries for Monitor, backend, and user frontend.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add shared telemetry stream contracts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

from core.pub.event.runtime import RuntimeMetadataEvent


@dataclass
class RobotPoseTelemetryEvent(RuntimeMetadataEvent):
    x: float = 0.0
    y: float = 0.0
    yaw: float = 0.0
    linear_speed: float = 0.0
    angular_speed: float = 0.0
    frame_id: str = "map"
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class RobotBatteryTelemetryEvent(RuntimeMetadataEvent):
    voltage_mv: int = 0
    source_key: str = ""
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class RobotImuTelemetryEvent(RuntimeMetadataEvent):
    ax: float = 0.0
    ay: float = 0.0
    az: float = 0.0
    gx: float = 0.0
    gy: float = 0.0
    gz: float = 0.0
    domain: str = "telemetry"
    visibility: str = "monitor"


@dataclass
class RobotHealthTelemetryEvent(RuntimeMetadataEvent):
    state: str = ""
    communication_ok: bool = True
    error_count: int = 0
    degraded: bool = False
    details: Dict[str, Any] = field(default_factory=dict)
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class CameraStreamTelemetryEvent(RuntimeMetadataEvent):
    active: bool = False
    width: int = 0
    height: int = 0
    fps: int = 0
    source_mode_label: str = "real"
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class LidarSummaryTelemetryEvent(RuntimeMetadataEvent):
    point_count: int = 0
    min_distance: float = 0.0
    max_distance: float = 0.0
    scan_time: float = 0.0
    domain: str = "telemetry"
    visibility: str = "monitor"


@dataclass
class MapSummaryTelemetryEvent(RuntimeMetadataEvent):
    map_id: str = ""
    resolution: float = 0.0
    width: int = 0
    height: int = 0
    version: str = ""
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class ActionSummaryTelemetryEvent(RuntimeMetadataEvent):
    command_id: str = ""
    op: str = ""
    status: str = ""
    message: str = ""
    domain: str = "telemetry"
    visibility: str = "user"


@dataclass
class ControlInputTelemetryEvent(RuntimeMetadataEvent):
    source_owner: str = ""
    linear_speed: float = 0.0
    angular_speed: float = 0.0
    emergency: bool = False
    domain: str = "telemetry"
    visibility: str = "monitor"
