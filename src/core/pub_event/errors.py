'''
:brief 全局错误事件定义
'''
from dataclasses import dataclass
from pathlib import Path

try:
    from core.EventBus import Event
except ImportError:
    import sys

    sys.path.append(str(Path(__file__).parent.parent.parent))
    from core.EventBus import Event


@dataclass
class BaseErrorEvent(Event):
    '''
    :brief 错误事件基类
    '''

    level: str = "ERROR"
    message: str = ""
    detail: str = ""


@dataclass
class SubsystemErrorEvent(BaseErrorEvent):
    '''
    :brief 子模块错误事件
    '''

    module: str = "unknown"


@dataclass
class FatalSubsystemErrorEvent(SubsystemErrorEvent):
    '''
    :brief 子模块致命错误事件
    '''

    level: str = "CRITICAL"


@dataclass
class ControllerErrorEvent(BaseErrorEvent):
    '''
    :brief 主控内部错误事件
    '''

    context: str = "main_controller"


@dataclass
class ExternalErrorEvent(BaseErrorEvent):
    '''
    :brief 外部依赖（如模型）错误事件
    '''

    provider: str = "external"
