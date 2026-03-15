'''
:brief 公共模块导出
:desc 包含系统公共事件和状态定义

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''

from . import event
from . import states

# 导出所有公共内容
from .event import *
from .states import *

__all__ = [
    'event',
    'states',
]


