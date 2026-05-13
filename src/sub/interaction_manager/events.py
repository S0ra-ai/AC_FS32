"""
:brief 交互管理器事件
:author AI
:date 2026/03/18
:version 1.0.1
:history
    1.0.1 - 2026/03/21
        :brief dead events 添加扩展预留文档
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class InteractionStateChangeEvent(Event):
    """
    :brief 交互状态变化事件
    :desc 扩展预留: 当前仅由 interaction_manager 发布, 尚无订阅者。
          可用于 UI 状态同步、日志审计、行为分析等场景。
    """

    old_state: str = "idle"
    new_state: str = "idle"
