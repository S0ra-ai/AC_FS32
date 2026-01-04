from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    import sys
    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event

@dataclass
class WakeWordDetectedEvent(Event):
    '''
    :brief 唤醒词检测事件
    '''
    wake_word: str = ""
    confidence: float = 0.0

@dataclass
class MicrophoneStartedEvent(Event):
    '''
    :brief 麦克风开启事件
    '''
    sample_rate: int = 16000
    channels: int = 1

@dataclass
class MicrophoneStoppedEvent(Event):
    '''
    :brief 麦克风关闭事件
    '''
    reason: str = ""

@dataclass
class VoiceRecognitionResultEvent(Event):
    '''
    :brief 语音识别结果事件
    '''
    text: str = ""
    language: str = ""
    confidence: float = 0.0
    processing_time: float = 0.0

@dataclass
class VoiceRecognitionStopEvent(Event):
    '''
    :brief 主控发出的停止事件
    '''
    reason: str = ""

@dataclass
class VoiceRecognitionErrorEvent(Event):
    '''
    :brief 语音识别错误事件
    '''
    error_type: str = ""
    error_message: str = ""
    is_fatal: bool = False

@dataclass
class ModelLoadedEvent(Event):
    '''
    :brief 模型加载完成事件
    '''
    model_name: str = ""
    model_size: str = ""
    load_time: float = 0.0

@dataclass
class ModelLoadErrorEvent(Event):
    '''
    :brief 模型加载错误事件
    '''
    model_name: str = ""
    error_message: str = ""
