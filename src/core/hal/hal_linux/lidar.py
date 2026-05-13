"""
:brief Linux 平台 LiDAR 设备驱动
:desc
    基于 LidarDriver 的 Linux 平台 LiDAR 实现。
    支持自动检测串口设备，优先检查 udev 符号链接 (/dev/ldlidar, /dev/lidar)。

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import glob
import logging
from typing import List, Optional

from ..base import LidarDeviceManager as BaseLidarDeviceManager, DeviceInfo
from ..lidar_driver import LidarDriver

logger = logging.getLogger(__name__)


class LinuxLidarDevice(LidarDriver):
    """
    :brief Linux 平台 LiDAR 设备
    :desc
        封装 LidarDriver，提供 Linux 平台特定的初始化和设备检测。
        优先检查 udev 符号链接 (/dev/ldlidar, /dev/lidar)，
        其次检查 /dev/ttyUSB* 等通用串口。
    """

    # 自动检测的串口路径模式
    AUTO_DETECT_PATTERNS = [
        "/dev/ldlidar",
        "/dev/lidar",
        "/dev/ttyUSB*",
        "/dev/ttyACM*",
        "/dev/serial/by-id/*lidar*",
        "/dev/serial/by-id/*LiDAR*",
    ]

    def __init__(
        self,
        port: Optional[str] = None,
        baudrate: int = 230400,
        lidar_type: str = "MS200",
        scan_frequency: int = 10,
    ):
        """
        :brief 初始化 Linux LiDAR 设备
        :param port: 串口路径，None 则自动检测
        :param baudrate: 波特率
        :param lidar_type: LiDAR 型号
        :param scan_frequency: 扫描频率 (Hz)
        """
        if port is None:
            port = self._auto_detect_port()
            if port is None:
                logger.warning("No LiDAR serial port detected, using /dev/ttyUSB0")
                port = "/dev/ttyUSB0"

        super().__init__(port, baudrate, lidar_type, scan_frequency)

    @classmethod
    def _auto_detect_port(cls) -> Optional[str]:
        """
        :brief 自动检测 LiDAR 串口
        :return: 检测到的串口路径，未找到返回 None
        """
        for pattern in cls.AUTO_DETECT_PATTERNS:
            matches = sorted(glob.glob(pattern))
            if matches:
                port = matches[0]
                logger.info(f"Auto-detected LiDAR port: {port}")
                return port
        return None


class LidarDeviceManager(BaseLidarDeviceManager):
    """
    :brief Linux LiDAR 设备管理器
    :desc 检测系统中可用的 LiDAR 串口设备
    """

    @staticmethod
    def list_devices() -> List[DeviceInfo]:
        """
        :brief 列出可用 LiDAR 串口设备
        :return: 设备信息列表
        """
        devices: List[DeviceInfo] = []
        seen: set = set()

        for pattern in LinuxLidarDevice.AUTO_DETECT_PATTERNS:
            for port_path in sorted(glob.glob(pattern)):
                if port_path in seen:
                    continue
                seen.add(port_path)

                devices.append(
                    DeviceInfo(
                        id=port_path,
                        name=f"LiDAR ({port_path})",
                        device_type="lidar",
                        extra={"port": port_path, "platform": "linux"},
                    )
                )

        return devices
