from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    # Fallback for standalone testing or different path structure
    import sys
    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event

@dataclass
class WakeupWordDetectedEvent(Event):
    '''
    :brief 唤醒词检测事件
    :description 当检测到唤醒词时触发的事件
    
    :attributes
        wakeup_word (str): 检测到的唤醒词
        confidence (float): 检测置信度 (0.0 - 1.0)
        audio_data (bytes): 检测到唤醒词的音频数据（可选）
    '''
    wakeup_word: str = ""
    confidence: float = 0.0
    audio_data: bytes = b""

@dataclass
class WakeupWordConfigEvent(Event):
    '''
    :brief 唤醒词配置事件
    :description 用于配置唤醒词的事件
    
    :attributes
        wakeup_words (list[str]): 唤醒词列表
        sensitivity (float): 检测灵敏度 (0.0 - 1.0)
        enabled (bool): 是否启用唤醒词检测
    '''
    wakeup_words: list[str] = None
    sensitivity: float = 0.5
    enabled: bool = True

    def __post_init__(self):
        if self.wakeup_words is None:
            self.wakeup_words = []