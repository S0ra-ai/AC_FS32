'''
:brief LLM Agent 模块事件定义
:desc 定义 LLM Agent 模块内部使用的事件类

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class LLMConversationClearEvent(Event):
    '''清除对话历史事件'''
    pass


@dataclass
class LLMModelSwitchEvent(Event):
    '''切换 LLM 模型事件'''
    model_type: str = "llm"   # "llm" 纯文本模型 | "vllm" 视觉模型
    model_name: str = ""      # 模型名称，如 "qwen-max-latest"


__all__ = [
    "LLMConversationClearEvent",
    "LLMModelSwitchEvent",
]
