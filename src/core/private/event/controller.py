'''
:brief 主控控制器事件
:desc 主控内部控制流程相关事件

:author k1d
:date 2026/01/07
:version 1.0.0
:history
    1.0.0 - 2026/01/07
        :brief 初始版本
'''
from dataclasses import dataclass, field
from typing import Optional
from core.EventBus import Event


@dataclass
class MainControllerShutdownEvent(Event):
    '''
    主控关闭事件
    :desc 通知系统即将关闭，各模块应进行清理
    '''
    reason: str = "normal"
    timeout: float = 5.0  # 等待子模块关闭的超时时间


@dataclass
class MainControllerRestartEvent(Event):
    '''
    主控重启事件
    :desc 通知系统即将重启
    '''
    reason: str = "requested"
    restart_delay: float = 1.0  # 重启延迟时间


@dataclass
class SubmoduleRestartRequestEvent(Event):
    '''
    子模块重启请求事件
    :desc 主控内部使用，请求重启指定子模块
    '''
    module_name: str = ""
    reason: str = "error_recovery"
    attempt: int = 1  # 重启尝试次数
