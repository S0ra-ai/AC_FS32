'''
:brief 硬件控制相关公共事件
'''
from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    import sys
    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event

@dataclass
class HardwareControlEvent(Event):
    '''
    :brief 硬件控制基础事件
    '''
    target_device: str = "unknown" # video, audio_in, audio_out
    action: str = "unknown" # start, stop

@dataclass
class VideoStreamControlEvent(HardwareControlEvent):
    '''
    :brief 视频流控制事件
    '''
    target_device: str = "video"
    width: int = 640
    height: int = 480
    fps: int = 30

@dataclass
class AudioInputStreamControlEvent(HardwareControlEvent):
    '''
    :brief 音频输入流控制事件
    '''
    target_device: str = "audio_in"
    sample_rate: int = 16000
    channels: int = 1

@dataclass
class AudioOutputStreamControlEvent(HardwareControlEvent):
    '''
    :brief 音频输出流控制事件
    '''
    target_device: str = "audio_out"
