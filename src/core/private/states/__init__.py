'''
:brief 主控私有状态键定义
:desc 仅供主控内部使用的状态键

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
    # Controller states
    'KEY_MAIN_SHUTDOWN_REQUESTED',
    'KEY_MAIN_RESTART_REQUESTED', 
    'KEY_MAIN_FATAL_ERROR_COUNT',
    'KEY_MAIN_LAST_ERROR_TIME',
    
    # Internal states
    'KEY_INTERNAL_SUBMODULES_STATUS',
    'KEY_INTERNAL_RESTART_ATTEMPTS',
    'KEY_INTERNAL_UPTIME',
]
