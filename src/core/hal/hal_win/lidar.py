"""
:brief Windows 平台 LiDAR 模拟实现
:desc
    提供 LiDAR 模拟器用于 Windows 开发环境测试。
    生成模拟的 360° 扫描数据（圆形房间 + 随机障碍物）。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import random
import logging
from typing import Any, Dict, List, Optional

from ..base import LidarDevice, ScanPoint, LidarDeviceManager as BaseLidarDeviceManager, DeviceInfo

logger = logging.getLogger(__name__)


class LidarSimulator(LidarDevice):
    """
    :brief Windows LiDAR 模拟器
    :desc
        生成模拟扫描数据用于开发测试。
        模拟一个圆形房间（半径可配置），可带随机障碍物。
    """

    def __init__(
        self,
        device_id: Any = "sim_lidar_0",
        scan_frequency: int = 10,
        room_radius: float = 5.0,
        num_obstacles: int = 3,
        points_per_scan: int = 360,
    ):
        """
        :brief 初始化 LiDAR 模拟器
        :param device_id: 模拟设备ID
        :param scan_frequency: 扫描频率 (Hz)
        :param room_radius: 模拟房间半径 (米)
        :param num_obstacles: 随机障碍物数量
        :param points_per_scan: 每圈扫描点数
        """
        super().__init__(device_id, scan_frequency)
        self._room_radius = room_radius
        self._num_obstacles = num_obstacles
        self._points_per_scan = points_per_scan
        self._obstacles: List[Dict[str, float]] = []
        self._scan_count = 0

    def open(self) -> bool:
        """
        :brief 打开模拟设备
        :return: 始终返回 True
        """
        if self._is_open:
            return True

        # 生成随机障碍物
        self._obstacles = []
        for _ in range(self._num_obstacles):
            angle = random.uniform(0, 360)
            distance = random.uniform(1.0, self._room_radius * 0.8)
            width = random.uniform(10, 40)  # 角度宽度
            self._obstacles.append(
                {
                    "center_angle": angle,
                    "distance": distance,
                    "width": width,
                }
            )

        self._is_open = True
        logger.info(
            f"LiDAR simulator opened: {self._device_id} (room={self._room_radius}m, obstacles={self._num_obstacles})"
        )
        return True

    def close(self) -> None:
        """
        :brief 关闭模拟设备
        """
        self.stop_scan()
        self._is_open = False
        self._obstacles.clear()
        logger.info(f"LiDAR simulator closed: {self._device_id}")

    def get_scan_data(self) -> Optional[List[ScanPoint]]:
        """
        :brief 生成模拟扫描数据
        :return: ScanPoint 列表
        """
        if not self._is_open:
            return None

        points: List[ScanPoint] = []
        angle_step = 360.0 / self._points_per_scan

        for i in range(self._points_per_scan):
            angle = i * angle_step
            distance = self._room_radius

            # 检查是否有障碍物遮挡
            for obs in self._obstacles:
                angle_diff = abs(angle - obs["center_angle"])
                if angle_diff > 180:
                    angle_diff = 360 - angle_diff

                if angle_diff < obs["width"] / 2:
                    distance = min(distance, obs["distance"])

            # 添加噪声
            noise = random.gauss(0, 0.02)
            distance = max(0.05, distance + noise)

            quality = random.randint(180, 255) if distance < self._room_radius else random.randint(80, 160)

            points.append(
                ScanPoint(
                    angle_deg=round(angle, 2),
                    distance_m=round(distance, 4),
                    quality=quality,
                )
            )

        self._scan_count += 1

        # 每 50 次扫描随机微调障碍物位置，模拟动态环境
        if self._scan_count % 50 == 0:
            for obs in self._obstacles:
                obs["center_angle"] = (obs["center_angle"] + random.uniform(-5, 5)) % 360
                obs["distance"] = max(
                    0.5,
                    min(
                        self._room_radius * 0.8,
                        obs["distance"] + random.uniform(-0.2, 0.2),
                    ),
                )

        return points


class LidarDeviceManager(BaseLidarDeviceManager):
    """
    :brief Windows LiDAR 设备管理器
    :desc 在 Windows 平台返回模拟 LiDAR 设备列表
    """

    @staticmethod
    def list_devices() -> List[DeviceInfo]:
        """
        :brief 列出可用 LiDAR 设备（模拟）
        :return: 设备信息列表
        """
        return [
            DeviceInfo(
                id="sim_lidar_0",
                name="LiDAR Simulator",
                device_type="lidar",
                extra={"type": "simulator", "platform": "windows"},
            )
        ]
