'''系统生命周期相关事件'''
from dataclasses import dataclass
from typing import Optional
from core.EventBus import Event


@dataclass
class SystemLifecycleEvent(Event):
    '''系统生命周期基础事件'''
    reason: str = ""
    detail: str = ""


@dataclass
class SystemStartingEvent(SystemLifecycleEvent):
    '''系统启动中事件'''
    pass


@dataclass
class SystemStartedEvent(SystemLifecycleEvent):
    '''系统已启动事件'''
    pass


@dataclass
class SystemStoppingEvent(SystemLifecycleEvent):
    '''系统停止中事件
    
    :param reason: 停止原因
        - "normal": 正常关闭
        - "restart": 系统重启
        - "fatal_error": 致命错误导致关闭
        - "user_request": 用户请求关闭
        - "exception": 未捕获异常
    '''
    pass


@dataclass
class SystemStoppedEvent(SystemLifecycleEvent):
    '''系统已停止事件'''
    pass


@dataclass
class SystemRestartingEvent(SystemLifecycleEvent):
    '''系统重启中事件'''
    error_count: int = 0
    restart_attempt: int = 0


@dataclass
class SystemRestartedEvent(SystemLifecycleEvent):
    '''系统已重启事件'''
    success: bool = True


@dataclass
class SystemShutdownRequestEvent(SystemLifecycleEvent):
    '''系统关闭请求事件'''
    graceful: bool = True  # 是否优雅关闭
    timeout: float = 5.0  # 关闭超时时间（秒）
