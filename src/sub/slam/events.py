"""
:brief SLAM 模块私有事件定义
:desc 定义 SLAM 模块内部使用的控制事件

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from __future__ import annotations

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class SlamStartEvent(Event):
    """启动 SLAM 建图"""

    pass


@dataclass
class SlamStopEvent(Event):
    """停止 SLAM 建图"""

    pass


@dataclass
class SlamSaveMapEvent(Event):
    """保存当前地图"""

    filename: str = ""  # 文件名（不含路径和后缀），为空则使用当前 map_id


@dataclass
class SlamLoadMapEvent(Event):
    """加载已有地图"""

    filename: str = ""  # 文件名（不含路径和后缀）


@dataclass
class SlamResetMapEvent(Event):
    """重置当前地图"""

    pass
