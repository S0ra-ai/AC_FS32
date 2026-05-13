"""
:brief LLM Service 事件定义
:desc 定义 LLM Service 模块的事件类

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class LLMServiceReadyEvent(Event):
    """LLM Service 就绪事件，所有依赖 LLM 的模块应等待此事件"""

    provider_name: str = ""
    model_info: str = ""


@dataclass
class LLMProviderSwitchEvent(Event):
    """请求切换 LLM Provider"""

    provider_name: str = ""


@dataclass
class LLMModelSwitchEvent(Event):
    """请求切换 LLM 模型"""

    model_type: str = "default"  # "default" | "vision"
    model_name: str = ""


__all__ = [
    "LLMServiceReadyEvent",
    "LLMProviderSwitchEvent",
    "LLMModelSwitchEvent",
]
