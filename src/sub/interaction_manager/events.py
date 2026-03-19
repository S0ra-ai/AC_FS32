'''
:brief 交互管理器事件
:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class InteractionStateChangeEvent(Event):
    '''交互状态变化事件'''
    old_state: str = "idle"
    new_state: str = "idle"
