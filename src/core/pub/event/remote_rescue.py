"""
:brief RES-06 远程救援通道公共事件
:desc 定义车端接收远程救援命令与返回执行结果的事件契约。

:author Copilot
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 添加 RemoteRescueCommandEvent 与 RemoteRescueResultEvent
"""

from dataclasses import dataclass, field
from typing import Any, Dict

from core.EventBus import Event


@dataclass
class RemoteRescueCommandEvent(Event):
    """远程救援命令事件"""

    command_type: str = ""
    command_id: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    device_id: str = ""
    operator_id: str = ""
    auth: Dict[str, Any] = field(default_factory=dict)
    raw_payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteRescueResultEvent(Event):
    """远程救援命令执行结果事件"""

    command_type: str = ""
    command_id: str = ""
    success: bool = False
    status: str = "failed"
    message: str = ""
    result: Dict[str, Any] = field(default_factory=dict)
    device_id: str = ""
    operator_id: str = ""
    error_code: str = ""
