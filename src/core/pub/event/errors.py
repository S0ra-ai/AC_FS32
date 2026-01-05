'''错误相关事件'''
from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class BaseErrorEvent(Event):
    '''错误事件基类'''
    level: str = "ERROR"
    message: str = ""
    detail: str = ""


@dataclass
class SubsystemErrorEvent(BaseErrorEvent):
    '''子模块错误事件'''
    module: str = "unknown"


@dataclass
class FatalSubsystemErrorEvent(SubsystemErrorEvent):
    '''子模块致命错误事件'''
    level: str = "CRITICAL"


@dataclass
class ControllerErrorEvent(BaseErrorEvent):
    '''主控内部错误事件'''
    context: str = "main_controller"


@dataclass
class ExternalErrorEvent(BaseErrorEvent):
    '''外部依赖错误事件（如模型库）'''
    provider: str = "external"
