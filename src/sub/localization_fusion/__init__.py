"""
:brief 定位融合子模块
:desc
    融合命令里程计、IMU 航向角速度和 LiDAR scan-to-scan 匹配，输出可被导航门禁
    使用的 LocalizationPoseEvent 与定位质量状态。该模块不伪造外部 RF2O/轮速反馈；
    扫描匹配仅在真实 LiDAR scan_points 足够且匹配置信度达标时参与位姿融合。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增定位融合与导航质量门禁基础
"""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Tuple

from core.init.submod import SubModule
from core.pub.event.localization import LocalizationPoseEvent, LocalizationQualityEvent
from core.pub.event.navigation import LidarScanEvent, MapUpdateEvent
from core.pub.states.localization import (
    KEY_LOCALIZATION_ACTIVE_MAP_ID,
    KEY_LOCALIZATION_ANGULAR_SPEED,
    KEY_LOCALIZATION_CONFIDENCE,
    KEY_LOCALIZATION_LINEAR_SPEED,
    KEY_LOCALIZATION_MAP_ACCEPTED,
    KEY_LOCALIZATION_POSE_VALID,
    KEY_LOCALIZATION_POSE_X,
    KEY_LOCALIZATION_POSE_Y,
    KEY_LOCALIZATION_POSE_YAW,
    KEY_LOCALIZATION_QUALITY_STATUS,
    KEY_LOCALIZATION_REASON,
    KEY_LOCALIZATION_SCAN_MATCH_CONFIDENCE,
    KEY_LOCALIZATION_SCAN_MATCH_DX,
    KEY_LOCALIZATION_SCAN_MATCH_DY,
    KEY_LOCALIZATION_SCAN_MATCH_DYAW,
    KEY_LOCALIZATION_UPDATED_AT,
)
from core.pub.states.system import KEY_SYSTEM_SIMULATION_MODE
from sub.controller.events import OdometryUpdateEvent, SensorDataEvent
from sub.logger import Logger

logger = Logger.get_logger("LocalizationFusion")


class LocalizationFusion(SubModule):
    """
    :brief 轻量定位融合模块
    :attention 当前实现不宣称具备完整 RF2O 精度，scan-to-scan 匹配用于约束漂移和质量门禁。
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "localization_fusion"
        self._confidence_min = 0.55
        self._odom_timeout_s = 1.0
        self._imu_timeout_s = 2.0
        self._scan_timeout_s = 2.0
        self._min_scan_points = 12
        self._yaw_gyro_alpha = 0.25
        self._map_required = True
        self._accept_local_map_updates = False
        self._scan_matching_enabled = True
        self._scan_match_min_points = 24
        self._scan_match_acceptance = 0.45
        self._scan_match_weight = 0.45
        self._scan_match_max_translation_m = 0.35
        self._scan_match_max_yaw_rad = 0.35
        self._scan_match_profile_bins = 90
        self._last_odom: Optional[OdometryUpdateEvent] = None
        self._last_odom_time = 0.0
        self._last_imu: Optional[Tuple[float, float, float, float, float, float]] = None
        self._last_imu_time = 0.0
        self._last_scan_points = 0
        self._last_scan_time = 0.0
        self._fused_yaw = 0.0
        self._fused_x = 0.0
        self._fused_y = 0.0
        self._scan_pose_x = 0.0
        self._scan_pose_y = 0.0
        self._scan_pose_yaw = 0.0
        self._scan_pose_initialized = False
        self._last_scan_features: Optional[Dict[str, Any]] = None
        self._last_scan_match_confidence = 0.0
        self._last_scan_match_delta = (0.0, 0.0, 0.0)

    def initialize(self, **kwargs: Any) -> None:
        config = self._load_config(
            "localization_fusion",
            overrides=kwargs,
            defaults={
                "quality": {
                    "confidence_min": 0.55,
                    "odom_timeout_s": 1.0,
                    "imu_timeout_s": 2.0,
                    "scan_timeout_s": 2.0,
                    "min_scan_points": 12,
                },
                "fusion": {"yaw_gyro_alpha": 0.25},
                "scan_matching": {
                    "enabled": True,
                    "min_points": 24,
                    "acceptance": 0.45,
                    "pose_weight": 0.45,
                    "max_translation_m": 0.35,
                    "max_yaw_rad": 0.35,
                    "profile_bins": 90,
                },
                "map_gate": {"required": True, "accept_local_map_updates": False},
            },
        )
        quality = config.get("quality", {})
        fusion = config.get("fusion", {})
        scan_matching = config.get("scan_matching", {})
        map_gate = config.get("map_gate", {})
        self._confidence_min = float(quality.get("confidence_min", 0.55))
        self._odom_timeout_s = float(quality.get("odom_timeout_s", 1.0))
        self._imu_timeout_s = float(quality.get("imu_timeout_s", 2.0))
        self._scan_timeout_s = float(quality.get("scan_timeout_s", 2.0))
        self._min_scan_points = int(quality.get("min_scan_points", 12))
        self._yaw_gyro_alpha = float(fusion.get("yaw_gyro_alpha", 0.25))
        self._scan_matching_enabled = bool(scan_matching.get("enabled", True))
        self._scan_match_min_points = int(scan_matching.get("min_points", 24))
        self._scan_match_acceptance = float(scan_matching.get("acceptance", 0.45))
        self._scan_match_weight = float(scan_matching.get("pose_weight", 0.45))
        self._scan_match_max_translation_m = float(scan_matching.get("max_translation_m", 0.35))
        self._scan_match_max_yaw_rad = float(scan_matching.get("max_yaw_rad", 0.35))
        self._scan_match_profile_bins = int(scan_matching.get("profile_bins", 90))
        self._map_required = bool(map_gate.get("required", True))
        self._accept_local_map_updates = bool(map_gate.get("accept_local_map_updates", False))

        self.eventBus.subscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.subscribe(SensorDataEvent, self._on_sensor_data)
        self.eventBus.subscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.subscribe(MapUpdateEvent, self._on_map_update)
        self._store_quality(False, 0.0, "unavailable", "no_pose")
        self._initialized = True
        logger.info("[LocalizationFusion] initialized")

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.eventBus.unsubscribe(OdometryUpdateEvent, self._on_odometry)
        self.eventBus.unsubscribe(SensorDataEvent, self._on_sensor_data)
        self.eventBus.unsubscribe(LidarScanEvent, self._on_lidar_scan)
        self.eventBus.unsubscribe(MapUpdateEvent, self._on_map_update)
        self._initialized = False

    def restart(self, **kwargs: Any) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def _source_mode(self) -> str:
        return "sim" if self.stateStore.get(KEY_SYSTEM_SIMULATION_MODE, False) else "real"

    def _on_odometry(self, event: OdometryUpdateEvent) -> None:
        now = time.time()
        dt = max(0.0, now - self._last_odom_time) if self._last_odom_time else 0.0
        self._last_odom = event
        self._last_odom_time = now
        if not self._scan_pose_initialized:
            self._scan_pose_x = event.x
            self._scan_pose_y = event.y
            self._scan_pose_yaw = event.yaw
            self._scan_pose_initialized = True
        self._fused_yaw = self._fuse_yaw(event.yaw, event.angular_speed, dt)
        self._publish_pose(now)

    def _on_sensor_data(self, event: SensorDataEvent) -> None:
        if event.imu is None or len(event.imu) < 6:
            return
        self._last_imu = tuple(float(v) for v in event.imu[:6])
        self._last_imu_time = time.time()
        self._publish_pose(self._last_imu_time)

    def _on_lidar_scan(self, event: LidarScanEvent) -> None:
        self._last_scan_points = len(event.scan_points or [])
        self._last_scan_time = time.time()
        self._update_scan_match(event.scan_points or [])
        self._publish_pose(self._last_scan_time)

    def _on_map_update(self, event: MapUpdateEvent) -> None:
        self.stateStore.set(KEY_LOCALIZATION_ACTIVE_MAP_ID, event.map_id)
        if self._accept_local_map_updates:
            self.stateStore.set(KEY_LOCALIZATION_MAP_ACCEPTED, True)
        self._publish_pose(time.time())

    def _fuse_yaw(self, odom_yaw: float, odom_w: float, dt: float) -> float:
        imu = self._last_imu
        if imu is None or dt <= 0.0:
            return odom_yaw
        gyro_yaw = self._fused_yaw + float(imu[5]) * dt
        if abs(float(imu[5])) < 1e-6:
            gyro_yaw = self._fused_yaw + odom_w * dt
        fused = (1.0 - self._yaw_gyro_alpha) * odom_yaw + self._yaw_gyro_alpha * gyro_yaw
        return math.atan2(math.sin(fused), math.cos(fused))

    def _update_scan_match(self, scan_points: List[Any]) -> None:
        features = self._scan_features(scan_points)
        if features is None:
            self._last_scan_match_confidence = 0.0
            self._last_scan_match_delta = (0.0, 0.0, 0.0)
            return
        if self._last_scan_features is None:
            self._last_scan_features = features
            return
        if not self._scan_matching_enabled:
            self._last_scan_features = features
            return

        dx, dy, dyaw, confidence = self._match_scans(self._last_scan_features, features)
        self._last_scan_match_confidence = confidence
        self._last_scan_match_delta = (dx, dy, dyaw)
        self.stateStore.set(KEY_LOCALIZATION_SCAN_MATCH_CONFIDENCE, confidence)
        self.stateStore.set(KEY_LOCALIZATION_SCAN_MATCH_DX, dx)
        self.stateStore.set(KEY_LOCALIZATION_SCAN_MATCH_DY, dy)
        self.stateStore.set(KEY_LOCALIZATION_SCAN_MATCH_DYAW, dyaw)

        if confidence >= self._scan_match_acceptance:
            self._apply_scan_delta(dx, dy, dyaw)
        self._last_scan_features = features

    def _scan_features(self, scan_points: List[Any]) -> Optional[Dict[str, Any]]:
        points = []
        profile = [None for _ in range(max(12, self._scan_match_profile_bins))]
        for raw in scan_points:
            parsed = self._parse_scan_point(raw)
            if parsed is None:
                continue
            angle, distance, quality = parsed
            if distance <= 0.03 or distance > 12.0 or quality <= 0:
                continue
            x = distance * math.cos(angle)
            y = distance * math.sin(angle)
            points.append((x, y))
            bin_index = int(((angle + math.pi) % (2.0 * math.pi)) / (2.0 * math.pi) * len(profile))
            current = profile[bin_index]
            if current is None or distance < current:
                profile[bin_index] = distance
        if len(points) < self._scan_match_min_points:
            return None
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        return {"points": points, "centroid": (cx, cy), "profile": profile}

    def _parse_scan_point(self, raw: Any) -> Optional[Tuple[float, float, int]]:
        if hasattr(raw, "angle_deg") and hasattr(raw, "distance_m"):
            return math.radians(float(raw.angle_deg)), float(raw.distance_m), int(getattr(raw, "quality", 1))
        if not isinstance(raw, (list, tuple)) or len(raw) < 2:
            return None
        angle = float(raw[0])
        if abs(angle) > 2.0 * math.pi:
            angle = math.radians(angle)
        distance = float(raw[1])
        quality = int(raw[2]) if len(raw) > 2 else 1
        return angle, distance, quality

    def _match_scans(self, previous: Dict[str, Any], current: Dict[str, Any]) -> Tuple[float, float, float, float]:
        dyaw, yaw_confidence = self._profile_yaw_delta(previous["profile"], current["profile"])
        if yaw_confidence < 0.55:
            dyaw = 0.0
        cos_yaw = math.cos(dyaw)
        sin_yaw = math.sin(dyaw)
        pcx, pcy = previous["centroid"]
        ccx, ccy = current["centroid"]
        rotated_cx = cos_yaw * ccx - sin_yaw * ccy
        rotated_cy = sin_yaw * ccx + cos_yaw * ccy
        dx = pcx - rotated_cx
        dy = pcy - rotated_cy
        translation = math.hypot(dx, dy)
        if translation > self._scan_match_max_translation_m or abs(dyaw) > self._scan_match_max_yaw_rad:
            return 0.0, 0.0, 0.0, 0.0
        translation_confidence = max(0.0, 1.0 - translation / max(self._scan_match_max_translation_m, 1e-6))
        confidence = 0.65 * yaw_confidence + 0.35 * translation_confidence
        return dx, dy, dyaw, max(0.0, min(1.0, confidence))

    def _profile_yaw_delta(
        self, previous: List[Optional[float]], current: List[Optional[float]]
    ) -> Tuple[float, float]:
        bins = min(len(previous), len(current))
        if bins == 0:
            return 0.0, 0.0
        max_shift = max(1, min(int(self._scan_match_max_yaw_rad / (2.0 * math.pi / bins)) + 1, bins // 8))
        best_shift = 0
        best_error = float("inf")
        best_overlap = 0
        for shift in range(-max_shift, max_shift + 1):
            total = 0.0
            overlap = 0
            for index in range(bins):
                prev = previous[index]
                curr = current[(index + shift) % bins]
                if prev is None or curr is None:
                    continue
                total += abs(prev - curr)
                overlap += 1
            if overlap == 0:
                continue
            error = total / overlap
            if error < best_error:
                best_error = error
                best_shift = shift
                best_overlap = overlap
        if best_overlap == 0:
            return 0.0, 0.0
        angle_per_bin = 2.0 * math.pi / bins
        dyaw = -best_shift * angle_per_bin
        overlap_score = min(1.0, best_overlap / max(1, self._scan_match_min_points))
        error_score = max(0.0, 1.0 - best_error / 0.35)
        return dyaw, max(0.0, min(1.0, 0.55 * overlap_score + 0.45 * error_score))

    def _apply_scan_delta(self, dx: float, dy: float, dyaw: float) -> None:
        heading = self._scan_pose_yaw
        global_dx = math.cos(heading) * dx - math.sin(heading) * dy
        global_dy = math.sin(heading) * dx + math.cos(heading) * dy
        self._scan_pose_x += global_dx
        self._scan_pose_y += global_dy
        self._scan_pose_yaw = math.atan2(
            math.sin(self._scan_pose_yaw + dyaw),
            math.cos(self._scan_pose_yaw + dyaw),
        )

    def _publish_pose(self, now: float) -> None:
        if self._last_odom is None:
            self._store_quality(False, 0.0, "unavailable", "no_odom")
            return
        confidence, reason = self._confidence(now)
        map_accepted = bool(self.stateStore.get(KEY_LOCALIZATION_MAP_ACCEPTED, False))
        valid = confidence >= self._confidence_min and (map_accepted or not self._map_required)
        status = "valid" if valid else ("degraded" if confidence > 0.0 else "unavailable")
        if self._map_required and not map_accepted:
            reason = "map_not_accepted"
        self._store_pose(self._last_odom, confidence, valid, status, reason, now)

    def _confidence(self, now: float) -> Tuple[float, str]:
        score = 0.0
        reason = ""
        odom_fresh = self._last_odom_time and now - self._last_odom_time <= self._odom_timeout_s
        imu_fresh = self._last_imu_time and now - self._last_imu_time <= self._imu_timeout_s
        scan_fresh = self._last_scan_time and now - self._last_scan_time <= self._scan_timeout_s
        if odom_fresh:
            score += 0.45
        else:
            reason = "stale_odom"
        if imu_fresh:
            score += 0.25
        if scan_fresh:
            score += min(0.20, 0.20 * (self._last_scan_points / max(1, self._min_scan_points)))
        if self._last_scan_match_confidence >= self._scan_match_acceptance:
            score += min(0.10, 0.10 * self._last_scan_match_confidence)
        if bool(self.stateStore.get(KEY_LOCALIZATION_MAP_ACCEPTED, False)) or not self._map_required:
            score += 0.10
        if not reason and not scan_fresh:
            reason = "no_recent_scan"
        if not reason and not imu_fresh:
            reason = "no_recent_imu"
        return min(1.0, score), reason

    def _store_pose(
        self,
        odom: OdometryUpdateEvent,
        confidence: float,
        valid: bool,
        status: str,
        reason: str,
        now: float,
    ) -> None:
        use_scan_pose = self._last_scan_match_confidence >= self._scan_match_acceptance and self._scan_pose_initialized
        weight = max(0.0, min(1.0, self._scan_match_weight if use_scan_pose else 0.0))
        self._fused_x = (1.0 - weight) * odom.x + weight * self._scan_pose_x
        self._fused_y = (1.0 - weight) * odom.y + weight * self._scan_pose_y
        self._fused_yaw = math.atan2(
            math.sin((1.0 - weight) * self._fused_yaw + weight * self._scan_pose_yaw),
            math.cos((1.0 - weight) * self._fused_yaw + weight * self._scan_pose_yaw),
        )
        self.stateStore.set(KEY_LOCALIZATION_POSE_X, self._fused_x)
        self.stateStore.set(KEY_LOCALIZATION_POSE_Y, self._fused_y)
        self.stateStore.set(KEY_LOCALIZATION_POSE_YAW, self._fused_yaw)
        self.stateStore.set(KEY_LOCALIZATION_LINEAR_SPEED, odom.linear_speed)
        self.stateStore.set(KEY_LOCALIZATION_ANGULAR_SPEED, odom.angular_speed)
        self._store_quality(valid, confidence, status, reason, now)
        event = LocalizationPoseEvent(
            source=self.module_name,
            source_mode=self._source_mode(),
            x=self._fused_x,
            y=self._fused_y,
            yaw=self._fused_yaw,
            linear_speed=odom.linear_speed,
            angular_speed=odom.angular_speed,
            confidence=confidence,
            valid=valid,
            map_id=self.stateStore.get(KEY_LOCALIZATION_ACTIVE_MAP_ID, ""),
            quality_status=status,
            scan_match_confidence=self._last_scan_match_confidence,
            pose_source="scan_match+odom" if use_scan_pose else "odom",
        )
        self.eventBus.publish(event)

    def _store_quality(
        self,
        valid: bool,
        confidence: float,
        status: str,
        reason: str,
        now: Optional[float] = None,
    ) -> None:
        self.stateStore.set(KEY_LOCALIZATION_POSE_VALID, valid)
        self.stateStore.set(KEY_LOCALIZATION_CONFIDENCE, confidence)
        self.stateStore.set(KEY_LOCALIZATION_QUALITY_STATUS, status)
        self.stateStore.set(KEY_LOCALIZATION_REASON, reason)
        self.stateStore.set(KEY_LOCALIZATION_UPDATED_AT, now if now is not None else time.time())
        self.eventBus.publish(
            LocalizationQualityEvent(
                source=self.module_name,
                source_mode=self._source_mode(),
                confidence=confidence,
                valid=valid,
                quality_status=status,
                reason=reason,
                map_id=self.stateStore.get(KEY_LOCALIZATION_ACTIVE_MAP_ID, ""),
            )
        )


__all__ = ["LocalizationFusion"]
