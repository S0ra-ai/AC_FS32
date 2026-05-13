"""
:brief 错误相关事件

:author k1d
:date 2026/01/04
:version 2.0.0
:history
    2.0.0 - 2026/03/19
        :brief 新增 error_code 字段，支持统一错误码
    1.0.0 - 2026/01/04
        :brief 初始版本
"""

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class BaseErrorEvent(Event):
    """错误事件基类"""

    level: str = "ERROR"
    error_code: str = ""
    message: str = ""
    detail: str = ""


@dataclass
class SubsystemErrorEvent(BaseErrorEvent):
    """子模块错误事件"""

    module: str = "unknown"


@dataclass
class FatalSubsystemErrorEvent(SubsystemErrorEvent):
    """子模块致命错误事件"""

    level: str = "CRITICAL"


@dataclass
class ControllerErrorEvent(BaseErrorEvent):
    """主控内部错误事件"""

    context: str = "main_controller"


@dataclass
class ExternalErrorEvent(BaseErrorEvent):
    """外部依赖错误事件（如模型库）"""

    provider: str = "external"
