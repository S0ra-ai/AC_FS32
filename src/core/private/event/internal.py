"""
:brief 主控内部诊断事件
:desc 主控内部诊断和监控相关事件

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
"""

from dataclasses import dataclass, field
from typing import Dict, Any
from core.EventBus import Event


@dataclass
class InternalStateSnapshotEvent(Event):
    """
    内部状态快照事件
    :desc 主控定期生成的系统状态快照
    """

    snapshot: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = 0.0


@dataclass
class InternalDiagnosticsEvent(Event):
    """
    内部诊断事件
    :desc 主控诊断信息
    """

    diagnostics_type: str = "general"  # general, memory, performance
    data: Dict[str, Any] = field(default_factory=dict)
