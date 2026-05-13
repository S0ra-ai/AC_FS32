"""
:brief RES-07 资源守护公共事件
:desc ResourceGuard 发布指标快照、告警、动作和返航请求。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 初始版本
"""

from dataclasses import dataclass, field
from typing import Dict, Optional

from core.EventBus import Event


@dataclass
class ResourceSnapshotEvent(Event):
    """资源指标快照事件"""

    metrics: Dict[str, Optional[float]] = field(default_factory=dict)


@dataclass
class ResourceWarningEvent(Event):
    """资源阈值告警事件"""

    resource: str = ""
    level: str = "WARNING"
    message: str = ""
    metrics: Dict[str, Optional[float]] = field(default_factory=dict)


@dataclass
class ResourceActionEvent(Event):
    """资源守护动作事件"""

    action: str = ""
    detail: str = ""


@dataclass
class ResourceReturnHomeRequestEvent(Event):
    """低电量自动返航请求事件"""

    reason: str = ""
    battery_percent: float = 0.0
