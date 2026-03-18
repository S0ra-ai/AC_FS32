'''
:brief 硬件控制相关事件

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 添加 LidarStreamControlEvent
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class HardwareControlEvent(Event):
    '''硬件控制基础事件'''
    # 目标设备: video, audio_in, audio_out, lidar
    target_device: str = "unknown"
    # 操作: start, stop
    action: str = "unknown"


@dataclass
class VideoStreamControlEvent(HardwareControlEvent):
    '''视频流控制事件'''
    target_device: str = "video"
    width: int = 640
    height: int = 480
    fps: int = 30


@dataclass
class AudioInputStreamControlEvent(HardwareControlEvent):
    '''音频输入流控制事件'''
    target_device: str = "audio_in"
    sample_rate: int = 16000
    channels: int = 1


@dataclass
class AudioOutputStreamControlEvent(HardwareControlEvent):
    '''音频输出流控制事件'''
    target_device: str = "audio_out"


@dataclass
class LidarStreamControlEvent(HardwareControlEvent):
    '''LiDAR 流控制事件'''
    target_device: str = "lidar"
    scan_frequency: int = 10
