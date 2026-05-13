"""
:brief Linux/ARM 平台硬件抽象层实现
:desc
    提供树莓派等 Linux ARM 平台的视频和音频设备驱动。
    视频: 基于 picamera2
    音频: 基于 pyalsaaudio

:author k1d
:date 2026/02/05
:version 1.0.0
:history
    1.0.0 - 2026/02/05
        :brief 初始版本
"""

from .video import Camera, VideoDeviceManager
from .sound import AudioInput, AudioOutput, AudioDeviceManager
from .lidar import LinuxLidarDevice, LidarDeviceManager

__all__ = [
    "Camera",
    "VideoDeviceManager",
    "AudioInput",
    "AudioOutput",
    "AudioDeviceManager",
    "LinuxLidarDevice",
    "LidarDeviceManager",
]
