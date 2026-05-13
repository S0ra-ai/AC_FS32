"""
:brief 系统生命周期相关事件

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any
from core.EventBus import Event


@dataclass
class SystemLifecycleEvent(Event):
    """系统生命周期基础事件"""

    reason: str = ""
    detail: str = ""


@dataclass
class SystemStartingEvent(SystemLifecycleEvent):
    """系统启动中事件"""

    pass


@dataclass
class SystemStartedEvent(SystemLifecycleEvent):
    """系统已启动事件"""

    pass


@dataclass
class SystemModeChangeEvent(SystemLifecycleEvent):
    """系统运行模式变化事件"""

    old_mode: str = "NORMAL"
    new_mode: str = "NORMAL"


@dataclass
class ConnectivityHeartbeatEvent(SystemLifecycleEvent):
    """后端/MQTT/WS 连通性心跳事件"""

    channel: str = "backend"
    connected: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConnectivityStatusEvent(SystemLifecycleEvent):
    """系统连通性状态变化事件"""

    status: str = "online"
    offline: bool = False
    channels: Dict[str, Any] = field(default_factory=dict)
    buffer_size: int = 0


@dataclass
class OfflineBufferFlushEvent(SystemLifecycleEvent):
    """离线缓冲 flush 尝试结果事件"""

    record_count: int = 0
    dropped_count: int = 0
    flushed: bool = False
    status: str = ""
    cache_path: str = ""


@dataclass
class SystemStoppingEvent(SystemLifecycleEvent):
    """系统停止中事件

    :param reason: 停止原因
        - "normal": 正常关闭
        - "restart": 系统重启
        - "fatal_error": 致命错误导致关闭
        - "user_request": 用户请求关闭
        - "exception": 未捕获异常
    """

    pass


@dataclass
class SystemStoppedEvent(SystemLifecycleEvent):
    """系统已停止事件"""

    pass


@dataclass
class SystemRestartingEvent(SystemLifecycleEvent):
    """系统重启中事件"""

    error_count: int = 0
    restart_attempt: int = 0


@dataclass
class SystemRestartedEvent(SystemLifecycleEvent):
    """系统已重启事件"""

    success: bool = True


@dataclass
class SystemShutdownRequestEvent(SystemLifecycleEvent):
    """系统关闭请求事件"""

    graceful: bool = True  # 是否优雅关闭
    timeout: float = 5.0  # 关闭超时时间（秒）


# ============ 子模块生命周期事件 ============


@dataclass
class SubmoduleLifecycleEvent(Event):
    """子模块生命周期基础事件"""

    module_name: str = ""
    reason: str = ""
    detail: str = ""


@dataclass
class SubmoduleReloadRequestEvent(SubmoduleLifecycleEvent):
    """子模块重载请求事件"""

    preserve_config: bool = True  # 是否保留原配置
    new_config: Optional[Dict[str, Any]] = None  # 新配置（可选）


@dataclass
class SubmoduleReloadingEvent(SubmoduleLifecycleEvent):
    """子模块重载中事件"""

    pass


@dataclass
class SubmoduleReloadedEvent(SubmoduleLifecycleEvent):
    """子模块重载完成事件"""

    success: bool = True
    error_message: str = ""


@dataclass
class SubmoduleStartedEvent(SubmoduleLifecycleEvent):
    """子模块启动完成事件"""

    pass


@dataclass
class SubmoduleStoppedEvent(SubmoduleLifecycleEvent):
    """子模块停止完成事件"""

    pass


@dataclass
class SubmoduleErrorEvent(SubmoduleLifecycleEvent):
    """子模块错误事件"""

    error_type: str = ""
    error_message: str = ""
    recoverable: bool = True
