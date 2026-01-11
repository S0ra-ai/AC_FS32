'''底盘控制相关事件

该文件定义了底盘控制模块中使用的所有事件类，用于在系统各模块之间传递底盘控制相关的信息。
所有事件类都继承自core.EventBus.Event基类，并使用dataclass装饰器简化定义。

:author yy
:date 2026/1/9
:version 0.3.0
:history
    0.3.0 - 2026/1/9
        :brief 重构事件定义，统一命名规范，删除重复事件
    0.2.0 - 2026/1/5
        :brief 修复dataclass字段顺序和类型声明
    0.1.1 - 2026/1/5
        :brief 增加通信状态和错误处理相关的事件
    0.1.0 - 2026/1/5
        :brief First Commit
'''

from dataclasses import dataclass
from typing import Optional
from core.EventBus import Event


@dataclass
class ChassisMoveEvent(Event):
    """底盘移动事件
    
    用于控制底盘按照指定的线速度和角速度进行移动
    """
    linear_speed: float = 0.0  # 线速度 (单位: m/s, 正数表示前进，负数表示后退)
    angular_speed: float = 0.0  # 角速度 (单位: rad/s, 正数表示顺时针转向，负数表示逆时针转向)


@dataclass
class ChassisStopEvent(Event):
    """底盘停止事件
    
    用于控制底盘停止移动
    """
    emergency: bool = False  # 是否紧急停止标志，True表示紧急停止，False表示正常停止


@dataclass
class ChassisBrakeEvent(Event):
    """底盘制动事件
    
    用于控制底盘进行制动操作
    """
    strength: float = 1.0  # 制动强度 (范围: 0.0-1.0，1.0表示最大制动力)


@dataclass
class ChassisStatusEvent(Event):
    """底盘状态事件
    
    用于发布底盘当前的状态信息
    """
    state: str = "IDLE"  # 状态名称 (例如: IDLE, MOVING, TURNING等)
    linear_speed: float = 0.0  # 当前线速度 (单位: m/s)
    angular_speed: float = 0.0  # 当前角速度 (单位: rad/s)
    communication_ok: bool = True  # 通信状态标志
    error_count: int = 0  # 错误计数


@dataclass
class ChassisConfigEvent(Event):
    """底盘配置事件
    
    用于更新底盘的配置参数
    """
    config: Optional[dict] = None  # 配置参数字典，包含各类底盘参数的键值对
    
    def __post_init__(self):
        if self.config is None:
            self.config = {}


@dataclass
class ChassisEmergencyStopEvent(Event):
    """底盘紧急停止事件
    
    用于触发底盘的紧急停止操作
    """
    reason: str = ""  # 紧急停止原因，用于记录和调试


@dataclass
class ChassisRecoveryEvent(Event):
    """底盘恢复事件
    
    用于从紧急停止状态恢复到底盘的正常运行状态
    """
    pass


@dataclass
class ChassisTeleopEvent(Event):
    """底盘遥控事件
    
    用于从遥控设备接收控制指令
    """
    linear_x: float = 0.0  # X轴线性速度 (前进/后退, 范围通常为-1.0到1.0)
    angular_z: float = 0.0  # Z轴角速度 (转向, 范围通常为-1.0到1.0)


@dataclass
class ChassisCommunicationEvent(Event):
    """底盘通信状态事件
    
    用于发布底盘与控制板的通信状态
    """
    communication_ok: bool = True  # 通信状态标志
    last_success_time: float = 0.0  # 最后一次成功通信时间
    time_since_last_success: float = 0.0  # 距离上次成功通信的时间
    error_count: int = 0  # 错误计数


@dataclass
class ChassisErrorEvent(Event):
    """底盘错误事件
    
    用于报告底盘发生的错误
    """
    error_type: str = ""  # 错误类型 (例如: COMMUNICATION_ERROR, INVALID_PARAMETER, TIMEOUT等)
    error_message: str = ""  # 错误消息
    error_details: Optional[dict] = None  # 错误详细信息
    timestamp: float = 0.0  # 错误发生时间
    
    def __post_init__(self):
        if self.error_details is None:
            self.error_details = {}
        if self.timestamp == 0.0:
            import time
            self.timestamp = time.time()


@dataclass
class ChassisParameterValidationEvent(Event):
    """底盘参数验证事件
    
    用于报告参数验证结果
    """
    parameter_name: str = ""  # 参数名称
    parameter_value: object = None  # 参数值
    is_valid: bool = False  # 是否有效
    validation_message: str = ""  # 验证消息


@dataclass
class ChassisStateChangeEvent(Event):
    """底盘状态变化事件
    
    用于发布底盘状态变化信息
    """
    old_state: str = ""  # 旧状态
    new_state: str = ""  # 新状态


@dataclass
class MotionEvent(Event):
    """运动事件
    
    用于触发小车按照指定参数进行运动
    """
    steering_angle: float = 0.0  # 转向角度 (单位: 度，正数表示右转，负数表示左转)
    speed: float = 0.0  # 速度 (单位: m/s，正数表示前进，负数表示后退)
    duration: float = 0.0  # 运动持续时间 (单位: 秒)


@dataclass
class MotionCompleteEvent(Event):
    """运动完成事件
    
    运动完成时发布
    """
    success: bool = True  # 运动是否成功完成
    actual_angle: float = 0.0  # 实际转向角度 (单位: 度)
    actual_duration: float = 0.0  # 实际运动持续时间 (单位: 秒)


@dataclass
class MotionErrorEvent(Event):
    """运动错误事件
    
    运动过程中发生错误时发布
    """
    error_type: str = ""  # 错误类型
    error_message: str = ""  # 错误消息
    fatal: bool = False  # 是否为致命错误


