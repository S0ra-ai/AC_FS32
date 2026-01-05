'''
:brief 公共模块导出
:desc 包含系统公共事件和状态定义

:modules
    - event: 公共事件定义
    - states: 公共状态键定义

:usage
    # 直接导入
    from core.pub import (
        VideoStreamControlEvent,
        KEY_SYSTEM_INITIALIZED,
    )
    
    # 或从子模块导入
    from core.pub.event import VideoStreamControlEvent
    from core.pub.states import KEY_SYSTEM_INITIALIZED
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


