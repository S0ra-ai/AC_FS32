'''
:brief 底盘控制相关事件
:desc
    定义底盘控制模块中使用的所有事件类，
    用于在系统各模块之间传递底盘控制相关的信息。

:author yy
:date 2026/01/09
:version 0.7.0
:history
    0.7.0 - 2026/03/21
        :brief 新增预制动作事件（ChassisPresetActionEvent）和动作常量
    0.6.0 - 2026/03/18
        :brief 新增四足平台事件（Stance/Gait/Action/Arm/SelfBalance）
    0.5.0 - 2026/03/18
        :brief 新增里程计相关事件（OdometryUpdateEvent, OdometryResetEvent）
    0.4.0 - 2026/02/05
        :brief 新增外设控制事件（Buzzer/LED/RGB/OLED）和传感器事件
    0.3.0 - 2026/01/09
        :brief 重构事件定义，统一命名规范，删除重复事件
    0.2.0 - 2026/01/05
        :brief 修复dataclass字段顺序和类型声明
    0.1.1 - 2026/01/05
        :brief 增加通信状态和错误处理相关的事件
    0.1.0 - 2026/01/05
        :brief First Commit
'''

from dataclasses import dataclass
from typing import Optional, List, Tuple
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


# ============ 外设控制事件 ============

@dataclass
class BuzzerEvent(Event):
    """蜂鸣器控制事件"""
    frequency: int = 1000  # 频率 (Hz)
    duration: float = 0.5  # 持续时间 (秒)


@dataclass
class LEDEvent(Event):
    """LED 控制事件"""
    on: bool = True  # True 开灯, False 关灯
    blink: bool = False  # 是否闪烁模式
    on_time: float = 0.5  # 闪烁亮灯时间 (秒)
    off_time: float = 0.5  # 闪烁灭灯时间 (秒)
    repeat: int = 3  # 闪烁次数
    led_id: int = 1  # LED 编号


@dataclass
class RGBEvent(Event):
    """RGB 灯控制事件"""
    colors: Optional[List[Tuple[int, int, int, int]]] = None  # [(index, r, g, b), ...]
    
    def __post_init__(self):
        if self.colors is None:
            self.colors = [(0, 0, 0, 0)]


@dataclass
class OLEDEvent(Event):
    """OLED 显示事件"""
    line: int = 0  # 行号
    text: str = ""  # 显示文本


# ============ 传感器事件 ============

@dataclass
class SensorRequestEvent(Event):
    """传感器数据请求事件
    
    请求一次性读取传感器数据
    """
    sensor_type: str = "all"  # 传感器类型: "imu" | "battery" | "all"


@dataclass
class SensorDataEvent(Event):
    """传感器数据事件
    
    传感器数据读取后发布
    """
    imu: Optional[tuple] = None  # (ax, ay, az, gx, gy, gz) 或 None
    battery_mv: Optional[int] = None  # 电池电压 (mV) 或 None


# ============ 里程计事件 ============

@dataclass
class OdometryUpdateEvent(Event):
    """里程计更新事件

    周期性发布底盘里程计数据，包含位姿和速度信息
    """
    x: float = 0.0                 # 位置 X (m)
    y: float = 0.0                 # 位置 Y (m)
    yaw: float = 0.0               # 航向角 (rad)
    linear_speed: float = 0.0      # 当前线速度 (m/s)
    angular_speed: float = 0.0     # 当前角速度 (rad/s)


@dataclass
class OdometryResetEvent(Event):
    """里程计重置事件

    重置里程计累积位姿为零
    """
    pass


# ============ 四足平台事件 ============

@dataclass
class PuppyStanceEvent(Event):
    """四足姿态控制事件

    设置机体高度、俯仰、横滚和重心偏移
    """
    height: float = -10.0       # 机体高度 (cm)，负值表示离地高度
    pitch: float = 0.0          # 俯仰角 (度)
    roll: float = 0.0           # 横滚角 (度)
    x_shift: float = -0.5       # 重心前后偏移 (cm)
    run_time: int = 500         # 执行时间 (ms)


@dataclass
class PuppyGaitEvent(Event):
    """四足步态切换事件

    切换步态类型（walk/trot/amble 等）
    """
    gait_name: str = "trot"     # 步态名称


@dataclass
class PuppyActionEvent(Event):
    """四足动作组执行事件

    播放预录的动作序列（.d6ac/.d6a 文件）
    """
    action_name: str = ""       # 动作名称（不含扩展名）
    wait: bool = False          # 是否等待动作完成


@dataclass
class PuppyActionCompleteEvent(Event):
    """四足动作完成事件

    动作组播放结束时发布
    """
    action_name: str = ""       # 动作名称
    success: bool = True        # 是否成功完成


@dataclass
class PuppyGoHomeEvent(Event):
    """四足回归站姿事件

    回到默认站立姿态
    """
    run_time: int = 500         # 执行时间 (ms)


@dataclass
class PuppyArmEvent(Event):
    """四足机械臂控制事件

    移动机械臂到指定坐标（使用逆运动学）
    """
    x: float = 8.51             # 目标 X 坐标 (cm)
    y: float = 0.0              # 目标 Y 坐标 (cm)
    z: float = 3.3              # 目标 Z 坐标 (cm)
    duration: int = 500         # 执行时间 (ms)


@dataclass
class PuppySelfBalanceEvent(Event):
    """四足 IMU 自平衡开关事件"""
    enabled: bool = True        # True 启用, False 关闭


# ============ 预制动作常量 ============

ACTION_FORWARD = "forward"          # 前进
ACTION_BACKWARD = "backward"        # 后退
ACTION_TURN_LEFT = "turn_left"      # 左转（前进+转向）
ACTION_TURN_RIGHT = "turn_right"    # 右转（前进+转向）
ACTION_ROTATE_LEFT = "rotate_left"  # 原地左旋
ACTION_ROTATE_RIGHT = "rotate_right"  # 原地右旋
ACTION_STOP = "stop"                # 停止
ACTION_ARC_LEFT = "arc_left"        # 弧线左转
ACTION_ARC_RIGHT = "arc_right"      # 弧线右转
ACTION_SPEED_UP = "speed_up"        # 加速
ACTION_SLOW_DOWN = "slow_down"      # 减速

ALL_PRESET_ACTIONS = [
    ACTION_FORWARD, ACTION_BACKWARD,
    ACTION_TURN_LEFT, ACTION_TURN_RIGHT,
    ACTION_ROTATE_LEFT, ACTION_ROTATE_RIGHT,
    ACTION_STOP,
    ACTION_ARC_LEFT, ACTION_ARC_RIGHT,
    ACTION_SPEED_UP, ACTION_SLOW_DOWN,
]


# ============ 预制动作事件 ============

@dataclass
class ChassisPresetActionEvent(Event):
    """底盘预制动作事件

    通用高层动作指令，自动适配当前平台（小车/小狗）。
    可用动作: forward, backward, turn_left, turn_right,
             rotate_left, rotate_right, stop,
             arc_left, arc_right, speed_up, slow_down
    """
    action: str = ""            # 动作名称（见 ACTION_* 常量）
    speed: float = 0.0          # 速度参数 (0.0 = 使用配置默认值)
    duration: float = 0.0       # 持续时间 (秒, 0.0 = 持续执行直到下一个指令)


@dataclass
class ChassisPresetActionCompleteEvent(Event):
    """预制动作完成事件

    定时动作执行完毕后发布
    """
    action: str = ""            # 动作名称
    success: bool = True        # 是否成功
    actual_duration: float = 0.0  # 实际执行时间 (秒)
