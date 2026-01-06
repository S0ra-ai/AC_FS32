'''
:brief 唤醒词检测模块事件定义
:desc 定义唤醒词检测相关的事件类型，包括唤醒词检测事件、状态变更事件等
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
class WakeupDetectedEvent(Event):
    '''
    :brief 唤醒词检测成功事件
    :desc 当检测到唤醒词时发布此事件
    '''
    wakeup_word: str = ""


@dataclass
class WakeupStartEvent(Event):
    '''
    :brief 唤醒词检测启动事件
    :desc 请求启动唤醒词检测时发布此事件
    '''
    pass


@dataclass
class WakeupStopEvent(Event):
    '''
    :brief 唤醒词检测停止事件
    :desc 请求停止唤醒词检测时发布此事件
    '''
    pass


@dataclass
class WakeupStateChangeEvent(Event):
    '''
    :brief 唤醒词检测状态变更事件
    :desc 当唤醒词检测模块状态发生变化时发布此事件
    '''
    old_state: str = ""
    new_state: str = ""


__all__ = [
    'WakeupDetectedEvent',
    'WakeupStartEvent',
    'WakeupStopEvent',
    'WakeupStateChangeEvent',
]
