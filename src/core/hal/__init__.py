'''
:brief 硬件抽象层
:description
    根据运行平台自动选择对应的硬件驱动实现。
    支持平台: Windows, Linux (包括树莓派)

:author k1d
:date 2026/02/05
:version 1.2.0
:history
    1.2.0 - 2026/03/18
        :brief 添加 LiDAR 设备支持
    1.1.0 - 2026/02/05
        :brief 添加 Linux/ARM 平台支持，添加 MotorDriver
    1.0.0 - 2025/12/27
        :brief 初始版本
'''
from __future__ import annotations

import sys
import platform
import logging

logger = logging.getLogger(__name__)

# 导出基类（始终可用）
from .base import (
    DeviceInfo,
    HALDevice,
    VideoDevice,
    AudioInputDevice,
    AudioOutputDevice,
    MotorDriverBase,
    LidarDevice,
    ScanPoint,
    VideoDeviceManager as BaseVideoDeviceManager,
    AudioDeviceManager as BaseAudioDeviceManager,
    LidarDeviceManager as BaseLidarDeviceManager,
)

# 导出电机驱动（跨平台，使用串口）
from .motor_driver import MotorDriver, Board

# 导出 LiDAR 驱动（跨平台，使用串口）
from .lidar_driver import LidarDriver

# 平台检测
_PLATFORM = sys.platform
_MACHINE = platform.machine().lower()

# 判断是否为 ARM 平台（树莓派等）
_IS_ARM = any(arm in _MACHINE for arm in ['arm', 'aarch'])
_IS_LINUX = _PLATFORM.startswith('linux')
_IS_WINDOWS = _PLATFORM.startswith('win')

logger.debug(f"Platform detection: platform={_PLATFORM}, machine={_MACHINE}, is_arm={_IS_ARM}")

# 根据平台导入对应实现
if _IS_WINDOWS:
    # Windows 平台
    from .hal_win import (
        Camera,
        VideoDeviceManager,
        AudioInput,
        AudioOutput,
        AudioDeviceManager,
        LidarSimulator,
        LidarDeviceManager,
    )
    logger.info("HAL: Using Windows backend (PyAudio + OpenCV)")
    
    # Linux 平台无 LinuxLidarDevice
    LinuxLidarDevice = None  # type: ignore
    
elif _IS_LINUX:
    # Linux 平台（包括树莓派）
    from .hal_linux import (
        Camera,
        VideoDeviceManager,
        AudioInput,
        AudioOutput,
        AudioDeviceManager,
        LinuxLidarDevice,
        LidarDeviceManager,
    )
    if _IS_ARM:
        logger.info("HAL: Using Linux ARM backend (picamera2 + pyalsaaudio)")
    else:
        logger.info("HAL: Using Linux backend (OpenCV + pyalsaaudio)")
    
    # Linux 平台无 LidarSimulator
    LidarSimulator = None  # type: ignore
    
else:
    # 不支持的平台，提供空实现
    logger.warning(f"Unsupported platform: {_PLATFORM}. HAL devices will not be available.")
    
    Camera = None  # type: ignore
    VideoDeviceManager = None  # type: ignore
    AudioInput = None  # type: ignore
    AudioOutput = None  # type: ignore
    AudioDeviceManager = None  # type: ignore
    LidarSimulator = None  # type: ignore
    LinuxLidarDevice = None  # type: ignore
    LidarDeviceManager = None  # type: ignore


def get_platform_info() -> dict:
    '''
    :brief 获取平台信息
    :return: 平台信息字典
    '''
    return {
        "platform": _PLATFORM,
        "machine": _MACHINE,
        "is_arm": _IS_ARM,
        "is_linux": _IS_LINUX,
        "is_windows": _IS_WINDOWS,
    }


def is_hal_available() -> bool:
    '''
    :brief 检查 HAL 是否可用
    :return: 可用返回 True
    '''
    return Camera is not None


__all__ = [
    # 基类
    'DeviceInfo',
    'HALDevice',
    'VideoDevice',
    'AudioInputDevice',
    'AudioOutputDevice',
    'MotorDriverBase',
    'LidarDevice',
    'ScanPoint',
    'BaseVideoDeviceManager',
    'BaseAudioDeviceManager',
    'BaseLidarDeviceManager',
    # 电机驱动
    'MotorDriver',
    'Board',
    # LiDAR 驱动
    'LidarDriver',
    # 平台实现（可能为 None）
    'Camera',
    'VideoDeviceManager',
    'AudioInput',
    'AudioOutput',
    'AudioDeviceManager',
    'LidarSimulator',
    'LinuxLidarDevice',
    'LidarDeviceManager',
    # 工具函数
    'get_platform_info',
    'is_hal_available',
]