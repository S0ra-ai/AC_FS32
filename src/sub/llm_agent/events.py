"""
:brief LLM Agent 模块事件定义
:desc 定义 LLM Agent 模块内部使用的事件类。
      注意：LLMModelSwitchEvent 已移至 sub.llm_service.events

:author AI
:date 2025/07/15
:version 2.0.0
:history
    2.0.0 - 2025/07/15
        :brief LLMModelSwitchEvent 移至 llm_service
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class LLMConversationClearEvent(Event):
    """清除对话历史事件"""

    pass


__all__ = [
    "LLMConversationClearEvent",
]
