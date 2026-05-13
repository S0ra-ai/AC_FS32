"""
:brief MQTT 客户端事件定义
:desc 定义 MQTT 连接状态和远程控制相关事件

:author
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
"""

from dataclasses import dataclass, field
from typing import Any, Dict

from core.EventBus import Event


@dataclass
class MqttConnectedEvent(Event):
    """MQTT 连接建立事件"""

    broker_url: str = ""
    device_id: str = ""


@dataclass
class MqttDisconnectedEvent(Event):
    """MQTT 连接断开事件"""

    reason: str = ""
    will_reconnect: bool = True


@dataclass
class RemoteCommandEvent(Event):
    """从服务器接收的远程控制指令"""

    command_type: str = ""
    command_id: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    device_id: str = ""
    auth: Dict[str, Any] = field(default_factory=dict)
    raw_payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RemoteConfigUpdateEvent(Event):
    """从服务器接收的配置更新"""

    config_key: str = ""
    config_value: str = ""


@dataclass
class TelemetryPublishEvent(Event):
    """请求发布遥测数据的事件（其他模块可发布此事件让 MQTT 转发）"""

    topic_suffix: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    qos: int = 0
