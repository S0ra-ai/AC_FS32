'''
:brief WebSocket 流数据事件定义

:author
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from dataclasses import dataclass, field
from typing import Any, Dict

from core.EventBus import Event


@dataclass
class StreamConnectedEvent(Event):
    '''WebSocket 流连接建立事件'''
    server_url: str = ""


@dataclass
class StreamDisconnectedEvent(Event):
    '''WebSocket 流连接断开事件'''
    reason: str = ""


@dataclass
class MapReceivedEvent(Event):
    '''从后端接收处理后的地图数据'''
    map_data_id: str = ""
    resolution: float = 0.05
    width: int = 0
    height: int = 0
    origin_x: float = 0.0
    origin_y: float = 0.0
