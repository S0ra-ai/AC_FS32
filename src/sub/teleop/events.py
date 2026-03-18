'''
:brief 遥控控制相关事件
:desc 定义遥控控制模块中使用的所有事件类

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''

from dataclasses import dataclass
from core.EventBus import Event


@dataclass
class TeleopEnableEvent(Event):
    """启用/禁用遥控"""
    enabled: bool = True


@dataclass
class TeleopModeChangeEvent(Event):
    """切换遥控输入源"""
    mode: str = "usb_gamepad"  # "usb_gamepad" | "stm32"


@dataclass
class TeleopSpeedScaleEvent(Event):
    """速度缩放变更通知"""
    scale: float = 0.5
