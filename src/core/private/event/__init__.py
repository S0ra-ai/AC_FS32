'''
:brief 主控私有事件定义
:desc 仅供主控内部使用的事件，子模块不应订阅或发布这些事件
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
