"""
:brief 校准模块事件定义
:desc 定义校准过程中使用的所有事件类型，包括校准请求、停止、进度和结果事件。

:author Hiwonder
:date 2025/01/15
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 新增硬件设备校准状态事件（HardwareCalibrationStatusEvent）
    1.0.0 - 2025/01/15
        :brief 初始创建
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any
from core.EventBus import Event


@dataclass
class CalibrationStartEvent(Event):
    """开始校准"""

    calibration_type: str = ""
    '''校准类型: "linear", "angular", "servo"'''
    target_value: float = 0.0
    """目标值: 线速度校准为目标距离(m)，角速度校准为目标角度(rad)，舵机校准为 servo_id"""


@dataclass
class CalibrationStopEvent(Event):
    """停止校准"""

    pass


@dataclass
class CalibrationResultEvent(Event):
    """校准结果"""

    calibration_type: str = ""
    """校准类型"""
    correction_factor: float = 1.0
    """修正系数"""
    message: str = ""
    """结果描述"""
    success: bool = True
    """是否成功"""


@dataclass
class CalibrationProgressEvent(Event):
    """校准进度"""

    calibration_type: str = ""
    """校准类型"""
    current_run: int = 0
    """当前运行轮次"""
    total_runs: int = 0
    """总轮次"""
    message: str = ""
    """进度描述"""


@dataclass
class ServoAdjustEvent(Event):
    """舵机调整事件（用户发送，调整舵机位置）"""

    servo_id: int = 1
    """舵机 ID"""
    direction: int = 0
    """调整方向: -1=减小, 0=不变, 1=增大"""
    step: int = 0
    """调整步长（0 表示使用默认步长）"""


@dataclass
class ServoConfirmEvent(Event):
    """舵机确认事件（用户确认当前舵机位置为中位）"""

    servo_id: int = 1
    """舵机 ID"""


@dataclass
class HardwareCalibrationStatusEvent(Event):
    """硬件校准状态查询结果事件"""

    status: Optional[Dict[str, Any]] = None
    """各设备校准状态"""

    def __post_init__(self):
        if self.status is None:
            self.status = {}


__all__ = [
    "CalibrationStartEvent",
    "CalibrationStopEvent",
    "CalibrationResultEvent",
    "CalibrationProgressEvent",
    "ServoAdjustEvent",
    "ServoConfirmEvent",
    "HardwareCalibrationStatusEvent",
]
