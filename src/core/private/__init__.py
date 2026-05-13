"""
:brief 主控私有模块
:desc
    包含仅主控内部使用的事件和状态定义。
    子模块不应导入此包中的内容。

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
"""

from . import event
from . import states

# 导出所有私有内容
from .event import *
from .states import *

__all__ = [
    "event",
    "states",
]
