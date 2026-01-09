'''TTS模块事件定义'''
from dataclasses import dataclass
from core.EventBus import Event

@dataclass
class TTSRequestEvent(Event):
    '''TTS语音合成请求事件'''
    text: str = "" 
    engine: str = None 
    rate: float = None 
    volume: float = None 
    model: str = None 
    priority: int = 0 

@dataclass
class TTSStateChangeEvent(Event):
    '''TTS状态变化事件'''
    old_state: str = "" 
    new_state: str = "" 
    reason: str = "" 

@dataclass
class TTSSpeakStartEvent(Event):
    '''TTS开始说话事件'''
    text: str = "" 
    request_id: str = None 

@dataclass
class TTSSpeakEndEvent(Event):
    '''TTS结束说话事件'''
    text: str = "" 
    request_id: str = None 
    success: bool = True 
    error: str = None 

@dataclass
class TTSEngineConfigEvent(Event):
    '''TTS引擎配置变更事件'''
    engine: str = None 
    rate: float = None 
    volume: float = None 
    model: str = None 

__all__ = [
    'TTSRequestEvent',
    'TTSStateChangeEvent',
    'TTSSpeakStartEvent',
    'TTSSpeakEndEvent',
    'TTSEngineConfigEvent',
]
