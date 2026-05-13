"""
:brief 日志模块事件定义
:desc 定义日志模块的所有事件类

:author k1d
:date 2025/12/28
:version 0.1.0
:history
    0.1.0 - 2025/12/28
        :brief 初始版本
"""

from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    import sys

    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event


@dataclass
class LogLevelChangeEvent(Event):
    """
    :brief 日志级别变更事件
    """

    level: str = "INFO"
