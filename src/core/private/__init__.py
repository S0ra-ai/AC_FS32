'''
:brief 主控私有模块
:desc 
    包含仅主控内部使用的事件和状态定义
    子模块不应导入此包中的内容

:modules
    - event: 主控私有事件定义
    - states: 主控私有状态键定义

:note
    与 core.pub 的区别：
    - pub: 公共定义，子模块可以使用
    - private: 私有定义，仅主控使用
'''

from . import event
from . import states

# 导出所有私有内容
from .event import *
from .states import *

__all__ = [
    'event',
    'states',
]
