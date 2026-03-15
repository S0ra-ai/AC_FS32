'''
:brief 公共事件导出
:desc 统一导出所有公共事件类

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''
from .hardware import (
    HardwareControlEvent,
    VideoStreamControlEvent,
    AudioInputStreamControlEvent,
    AudioOutputStreamControlEvent
)
from .errors import (
    BaseErrorEvent,
    SubsystemErrorEvent,
    FatalSubsystemErrorEvent,
    ControllerErrorEvent,
    ExternalErrorEvent,
)
from .lifecycle import (
    SystemLifecycleEvent,
    SystemStartingEvent,
    SystemStartedEvent,
    SystemStoppingEvent,
    SystemStoppedEvent,
    SystemRestartingEvent,
    SystemRestartedEvent,
    SystemShutdownRequestEvent,
    # 子模块生命周期事件
    SubmoduleLifecycleEvent,
    SubmoduleReloadRequestEvent,
    SubmoduleReloadingEvent,
    SubmoduleReloadedEvent,
    SubmoduleStartedEvent,
    SubmoduleStoppedEvent,
    SubmoduleErrorEvent,
)

__all__ = [
    'HardwareControlEvent',
    'VideoStreamControlEvent',
    'AudioInputStreamControlEvent',
    'AudioOutputStreamControlEvent',
    'BaseErrorEvent',
    'SubsystemErrorEvent',
    'FatalSubsystemErrorEvent',
    'ControllerErrorEvent',
    'ExternalErrorEvent',
    'SystemLifecycleEvent',
    'SystemStartingEvent',
    'SystemStartedEvent',
    'SystemStoppingEvent',
    'SystemStoppedEvent',
    'SystemRestartingEvent',
    'SystemRestartedEvent',
    'SystemShutdownRequestEvent',
    # 子模块生命周期事件
    'SubmoduleLifecycleEvent',
    'SubmoduleReloadRequestEvent',
    'SubmoduleReloadingEvent',
    'SubmoduleReloadedEvent',
    'SubmoduleStartedEvent',
    'SubmoduleStoppedEvent',
    'SubmoduleErrorEvent',
]
