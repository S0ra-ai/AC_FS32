'''
:brief 硬件控制相关事件

:author k1d
:date 2026/01/04
:version 1.3.0
:history
    1.3.0 - 2026/03/18
        :brief 添加硬件校准事件（HardwareCalibrationStartEvent, CalibrationProgressEvent, CalibrationCompleteEvent, CalibrationErrorEvent）
    1.2.0 - 2026/03/18
        :brief 添加 PlaySoundEvent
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


# ============ 硬件校准事件 ============

@dataclass
class HardwareCalibrationStartEvent(Event):
    '''校准启动事件'''
    device_type: str = "unknown"     # "imu" | "camera" | "lidar"
    calibration_type: str = "full"   # "quick" | "full"


@dataclass
class CalibrationProgressEvent(Event):
    '''校准进度事件'''
    device_type: str = ""
    progress: int = 0              # 0-100
    message: str = ""              # 进度描述
    guide_text: str = ""           # TTS 播报的引导文本


@dataclass
class CalibrationCompleteEvent(Event):
    '''校准完成事件'''
    device_type: str = ""
    success: bool = True
    message: str = ""


@dataclass
class CalibrationErrorEvent(Event):
    '''校准错误事件'''
    device_type: str = ""
    error_message: str = ""
    recoverable: bool = True


@dataclass
class PlaySoundEvent(Event):
    '''播放音效事件'''
    sound_name: str = ""       # 音效名称（不含扩展名）
    priority: int = 5          # 优先级（1-10，10最高）
    blocking: bool = False     # 是否阻塞等待播放完成
