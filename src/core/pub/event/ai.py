'''
:brief AI/LLM 相关公共事件
:desc 定义 AI Agent 请求、响应、动作执行、动作结果等事件

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2025/07/15
        :brief 新增 intent/need_confirm/need_vision 字段，新增 ActionResultEvent
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, List
from core.EventBus import Event


@dataclass
class AgentRequestEvent(Event):
    '''AI Agent 请求事件'''
    text: str = ""             # 用户输入文本
    include_vision: bool = False  # 是否包含视觉信息


@dataclass
class AgentResponseEvent(Event):
    '''AI Agent 响应事件'''
    response_text: str = ""    # 自然语言回复
    actions: Optional[List] = None  # 结构化动作列表
    intent: str = "question"   # question | command | calibration | config
    need_confirm: bool = False # 是否需要用户确认
    need_vision: bool = False  # 是否需要摄像头画面

    def __post_init__(self):
        if self.actions is None:
            self.actions = []


@dataclass
class AgentActionEvent(Event):
    '''AI Agent 动作执行事件'''
    action_type: str = ""      # 动作类型
    action_params: Optional[dict] = None

    def __post_init__(self):
        if self.action_params is None:
            self.action_params = {}


@dataclass
class ActionResultEvent(Event):
    '''动作执行结果事件'''
    action_type: str = ""      # 动作类型
    success: bool = True       # 是否成功
    message: str = ""          # 结果描述
    action_params: Optional[dict] = None

    def __post_init__(self):
        if self.action_params is None:
            self.action_params = {}
