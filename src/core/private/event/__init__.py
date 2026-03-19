'''
:brief 主控私有事件定义
:desc 仅供主控内部使用的事件

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
'''

from .controller import *
from .internal import *

__all__ = [
    # Controller events
    'MainControllerShutdownEvent',
    'MainControllerRestartEvent',
    'SubmoduleRestartRequestEvent',
    
    # Internal events  
    'InternalStateSnapshotEvent',
    'InternalDiagnosticsEvent',
]
