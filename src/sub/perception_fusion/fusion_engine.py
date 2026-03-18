'''
:brief 融合引擎核心逻辑
:desc 实现多传感器数据融合，包含 TrackedObject 数据结构、
      简易卡尔曼预测/更新、最近邻匹配和坐标变换。
      将 LiDAR、视觉检测、追踪结果统一到世界坐标系下的对象列表。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''
from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Tuple

import numpy as np


@dataclass
class TrackedObject:
    '''
    :brief 融合跟踪对象
    :desc 表示一个经过多传感器融合跟踪的物体
    '''
    id: str = ""
    object_type: str = "unknown"    # "obstacle", "person", "object"
    x: float = 0.0                  # 世界坐标 x (m)
    y: float = 0.0                  # 世界坐标 y (m)
    vx: float = 0.0                 # 速度 x (m/s)
    vy: float = 0.0                 # 速度 y (m/s)
    confidence: float = 0.0
    last_seen: float = 0.0          # time.monotonic() 时间戳
    source: str = "unknown"         # "lidar", "vision", "fused"
    hit_count: int = 1              # 被观测到的次数

    def to_dict(self) -> Dict:
        '''转换为字典'''
        return {
            "id": self.id,
            "object_type": self.object_type,
            "x": self.x,
            "y": self.y,
            "vx": self.vx,
            "vy": self.vy,
            "confidence": self.confidence,
            "last_seen": self.last_seen,
            "source": self.source,
        }


class FusionEngine:
    '''
    :brief 感知融合核心引擎
    :desc
        负责将来自 LiDAR、视觉检测、目标追踪的观测数据融合到
        统一的世界坐标系跟踪对象列表中。
        使用简易卡尔曼滤波进行位置/速度估计，
        使用最近邻匹配进行跨帧对象关联。
    '''

    def __init__(
        self,
        match_distance_threshold: float = 0.5,
        process_noise: float = 0.1,
        measurement_noise: float = 0.3,
        camera_fov_h: float = 62.0,
        image_width: int = 640,
        image_height: int = 480,
        focal_length_px: float = 500.0,
    ):
        '''
        :brief 初始化融合引擎
        :param match_distance_threshold: 匹配距离阈值 (m)
        :param process_noise: 过程噪声 (卡尔曼)
        :param measurement_noise: 观测噪声 (卡尔曼)
        :param camera_fov_h: 相机水平视场角 (deg)
        :param image_width: 图像宽度 (px)
        :param image_height: 图像高度 (px)
        :param focal_length_px: 相机焦距 (px)
        '''
        self._objects: Dict[str, TrackedObject] = {}
        self._match_threshold = match_distance_threshold
        self._process_noise = process_noise
        self._measurement_noise = measurement_noise

        # 相机参数
        self._camera_fov_h = math.radians(camera_fov_h)
        self._image_width = image_width
        self._image_height = image_height
        self._focal_length_px = focal_length_px

        # 每个对象的协方差 (简化为标量方差)
        self._covariances: Dict[str, float] = {}

        self._next_id_counter = 0

    # ============ 公共方法 ============

    def update_from_lidar(
        self,
        scan_points: List,
        robot_x: float = 0.0,
        robot_y: float = 0.0,
        robot_yaw: float = 0.0,
    ) -> None:
        '''
        :brief 从 LiDAR 扫描数据更新
        :param scan_points: 扫描点列表，每项为 (angle_deg, distance_m, ...) 或 dict
        :param robot_x: 机器人世界坐标 x
        :param robot_y: 机器人世界坐标 y
        :param robot_yaw: 机器人航向角 (rad)
        '''
        now = time.monotonic()
        observations: List[TrackedObject] = []

        for point in scan_points:
            angle_deg, distance = self._parse_scan_point(point)
            if distance <= 0.01 or distance > 12.0:
                continue

            angle_rad = math.radians(angle_deg) + robot_yaw
            wx = robot_x + distance * math.cos(angle_rad)
            wy = robot_y + distance * math.sin(angle_rad)

            observations.append(TrackedObject(
                id="",
                object_type="obstacle",
                x=wx,
                y=wy,
                confidence=0.8,
                last_seen=now,
                source="lidar",
            ))

        self._match_and_update(observations, now)

    def update_from_vision(
        self,
        detections: List[Dict],
        robot_x: float = 0.0,
        robot_y: float = 0.0,
        robot_yaw: float = 0.0,
    ) -> None:
        '''
        :brief 从视觉检测结果更新
        :desc 根据边界框大小近似估计深度，转换到世界坐标
        :param detections: 检测结果列表，每项为 dict
        :param robot_x: 机器人世界坐标 x
        :param robot_y: 机器人世界坐标 y
        :param robot_yaw: 机器人航向角 (rad)
        '''
        now = time.monotonic()
        observations: List[TrackedObject] = []

        for det in detections:
            obs = self._detection_to_world(det, robot_x, robot_y, robot_yaw, now)
            if obs is not None:
                observations.append(obs)

        self._match_and_update(observations, now)

    def update_from_tracking(
        self,
        tracking_result: Dict,
        robot_x: float = 0.0,
        robot_y: float = 0.0,
        robot_yaw: float = 0.0,
    ) -> None:
        '''
        :brief 从目标追踪结果更新
        :param tracking_result: 追踪结果 dict (x, y, width, height, confidence, ...)
        :param robot_x: 机器人世界坐标 x
        :param robot_y: 机器人世界坐标 y
        :param robot_yaw: 机器人航向角 (rad)
        '''
        now = time.monotonic()

        det = {
            "x": tracking_result.get("x", 0.0),
            "y": tracking_result.get("y", 0.0),
            "width": tracking_result.get("width", 0.0),
            "height": tracking_result.get("height", 0.0),
            "confidence": tracking_result.get("confidence", 0.5),
            "label": tracking_result.get("target_type", "tracked"),
        }

        obs = self._detection_to_world(det, robot_x, robot_y, robot_yaw, now)
        if obs is not None:
            obs.source = "vision"
            self._match_and_update([obs], now)

    def predict(self, dt: float) -> None:
        '''
        :brief 预测所有对象位置向前 dt 秒
        :param dt: 时间步长 (s)
        '''
        if dt <= 0:
            return

        for obj_id, obj in self._objects.items():
            obj.x += obj.vx * dt
            obj.y += obj.vy * dt

            # 增加协方差 (不确定性随时间增长)
            if obj_id in self._covariances:
                self._covariances[obj_id] += self._process_noise * dt

    def get_objects(self) -> List[TrackedObject]:
        '''
        :brief 获取所有当前跟踪对象
        :return: TrackedObject 列表
        '''
        return list(self._objects.values())

    def cleanup(self, max_age: float = 2.0) -> int:
        '''
        :brief 清理过期对象
        :param max_age: 最大存活时间 (s)
        :return: 被移除的对象数量
        '''
        now = time.monotonic()
        expired = [
            oid for oid, obj in self._objects.items()
            if (now - obj.last_seen) > max_age
        ]
        for oid in expired:
            del self._objects[oid]
            self._covariances.pop(oid, None)
        return len(expired)

    def clear(self) -> None:
        '''清空所有跟踪对象'''
        self._objects.clear()
        self._covariances.clear()

    # ============ 内部方法 ============

    def _generate_id(self) -> str:
        '''生成唯一对象 ID'''
        self._next_id_counter += 1
        return f"obj_{self._next_id_counter:04d}"

    def _parse_scan_point(self, point) -> Tuple[float, float]:
        '''
        :brief 解析 LiDAR 扫描点
        :return: (angle_deg, distance_m)
        '''
        if isinstance(point, (list, tuple)) and len(point) >= 2:
            return float(point[0]), float(point[1])
        if isinstance(point, dict):
            return float(point.get("angle", 0)), float(point.get("distance", 0))
        return 0.0, 0.0

    def _detection_to_world(
        self,
        det: Dict,
        robot_x: float,
        robot_y: float,
        robot_yaw: float,
        now: float,
    ) -> Optional[TrackedObject]:
        '''
        :brief 将视觉检测结果转换到世界坐标
        :desc 使用归一化坐标和边界框大小估计深度
        '''
        bbox_w = float(det.get("width", 0))
        bbox_h = float(det.get("height", 0))
        cx = float(det.get("x", 0))
        cy = float(det.get("y", 0))
        confidence = float(det.get("confidence", 0.5))
        label = str(det.get("label", det.get("class", "object")))

        # 计算深度估计
        ref_size = max(bbox_w, bbox_h)
        if ref_size < 0.01:
            return None

        # 如果坐标是归一化的 (0~1)，转换为像素坐标
        if 0 < cx <= 1.0 and 0 < cy <= 1.0:
            px_cx = cx * self._image_width
            px_ref = ref_size * self._image_width
        else:
            px_cx = cx
            px_ref = ref_size

        if px_ref < 1.0:
            return None

        # 近似深度：假设典型物体尺寸 ~0.3m
        typical_object_size = 0.3
        depth = (typical_object_size * self._focal_length_px) / px_ref
        depth = min(depth, 10.0)

        # 水平角度偏移
        offset_px = px_cx - self._image_width / 2.0
        angle_offset = math.atan2(offset_px, self._focal_length_px)

        # 世界坐标
        world_angle = robot_yaw + angle_offset
        wx = robot_x + depth * math.cos(world_angle)
        wy = robot_y + depth * math.sin(world_angle)

        return TrackedObject(
            id="",
            object_type=label,
            x=wx,
            y=wy,
            confidence=confidence,
            last_seen=now,
            source="vision",
        )

    def _match_and_update(self, observations: List[TrackedObject], now: float) -> None:
        '''
        :brief 最近邻匹配并更新/创建跟踪对象
        :param observations: 新观测列表
        :param now: 当前时间
        '''
        if not observations:
            return

        existing_ids = list(self._objects.keys())
        used_existing: set = set()
        used_obs: set = set()

        # 计算所有配对的距离
        pairs: List[Tuple[float, int, str]] = []
        for obs_idx, obs in enumerate(observations):
            for eid in existing_ids:
                eobj = self._objects[eid]
                dist = math.hypot(obs.x - eobj.x, obs.y - eobj.y)
                if dist < self._match_threshold:
                    pairs.append((dist, obs_idx, eid))

        # 贪心最近邻匹配
        pairs.sort(key=lambda p: p[0])
        for dist, obs_idx, eid in pairs:
            if obs_idx in used_obs or eid in used_existing:
                continue
            self._kalman_update(eid, observations[obs_idx], now)
            used_existing.add(eid)
            used_obs.add(obs_idx)

        # 未匹配的观测创建为新对象
        for obs_idx, obs in enumerate(observations):
            if obs_idx not in used_obs:
                new_id = self._generate_id()
                obs.id = new_id
                obs.last_seen = now
                self._objects[new_id] = obs
                self._covariances[new_id] = self._measurement_noise

    def _kalman_update(self, obj_id: str, observation: TrackedObject, now: float) -> None:
        '''
        :brief 简化卡尔曼更新
        :desc 更新位置和速度估计
        '''
        obj = self._objects[obj_id]
        dt = now - obj.last_seen
        if dt < 0.001:
            dt = 0.001

        # 预测协方差
        P = self._covariances.get(obj_id, self._measurement_noise)
        P_pred = P + self._process_noise * dt

        # 卡尔曼增益
        R = self._measurement_noise
        K = P_pred / (P_pred + R)

        # 位置创新
        innov_x = observation.x - obj.x
        innov_y = observation.y - obj.y

        # 更新位置
        obj.x += K * innov_x
        obj.y += K * innov_y

        # 更新速度估计
        if dt > 0.01:
            new_vx = innov_x / dt
            new_vy = innov_y / dt
            alpha = min(K, 0.5)
            obj.vx = (1 - alpha) * obj.vx + alpha * new_vx
            obj.vy = (1 - alpha) * obj.vy + alpha * new_vy

        # 更新协方差
        self._covariances[obj_id] = (1 - K) * P_pred

        # 更新元数据
        obj.last_seen = now
        obj.hit_count += 1
        obj.confidence = min(1.0, observation.confidence * 0.3 + obj.confidence * 0.7)

        # 如果多个传感器观测到，标记为 fused
        if observation.source != obj.source and obj.source != "fused":
            obj.source = "fused"
