'''
:brief 底盘控制模块状态键定义
:desc 定义底盘控制模块使用的所有状态键和默认值，支持阿克曼转向底盘控制
:author yy
:date 2026/01/09
:version 0.5.0
:history
    0.5.0 - 2026/03/21
        :brief 新增预制动作状态键
    0.4.0 - 2026/03/18
        :brief 新增里程计和运动学类型状态键
    0.3.0 - 2026/01/09
        :brief 更新版本与控制器保持一致，支持阿克曼转向控制
        :details 优化状态定义，增加运动状态和错误状态枚举
    0.2.0 - 2026/01/05
        :brief 统一注释风格，添加默认值常量
    0.1.1 - 2026/01/05
        :brief 增加通信状态和错误处理相关的状态键
    0.1.0 - 2026/01/05
        :brief First Commit
'''
from typing import Literal


'''
底盘当前状态
:type str
:values IDLE | MOVING | TURNING | BRAKING | EMERGENCY_STOP
'''
KEY_CHASSIS_STATE = "chassis.state"

'''
当前线速度
:type float
:values 浮点数，单位：m/s
'''
KEY_CHASSIS_CURRENT_LINEAR_SPEED = "chassis.current_linear_speed"

'''
当前角速度
:type float
:values 浮点数，单位：rad/s
'''
KEY_CHASSIS_CURRENT_ANGULAR_SPEED = "chassis.current_angular_speed"

'''
目标线速度
:type float
:values 浮点数，单位：m/s
'''
KEY_CHASSIS_TARGET_LINEAR_SPEED = "chassis.target_linear_speed"

'''
目标角速度
:type float
:values 浮点数，单位：rad/s
'''
KEY_CHASSIS_TARGET_ANGULAR_SPEED = "chassis.target_angular_speed"

'''
轴距
:type float
:values 浮点数，单位：m
'''
KEY_CHASSIS_WHEELBASE = "chassis.wheelbase"

'''
轮距
:type float
:values 浮点数，单位：m
'''
KEY_CHASSIS_TRACK_WIDTH = "chassis.track_width"

'''
车轮直径
:type float
:values 浮点数，单位：m
'''
KEY_CHASSIS_WHEEL_DIAMETER = "chassis.wheel_diameter"

'''
最大线速度
:type float
:values 浮点数，单位：m/s
'''
KEY_CHASSIS_MAX_LINEAR_SPEED = "chassis.max_linear_speed"

'''
最大角速度
:type float
:values 浮点数，单位：rad/s
'''
KEY_CHASSIS_MAX_ANGULAR_SPEED = "chassis.max_angular_speed"

'''
最大转向角度
:type float
:values 浮点数，单位：度
'''
KEY_CHASSIS_MAX_STEERING_ANGLE = "chassis.max_steering_angle"

'''
左后电机ID
:type int
:values 整数，硬件设备ID
'''
KEY_CHASSIS_LEFT_REAR_MOTOR_ID = "chassis.left_rear_motor_id"

'''
右后电机ID
:type int
:values 整数，硬件设备ID
'''
KEY_CHASSIS_RIGHT_REAR_MOTOR_ID = "chassis.right_rear_motor_id"

'''
转向舵机ID
:type int
:values 整数，硬件设备ID
'''
KEY_CHASSIS_STEERING_SERVO_ID = "chassis.steering_servo_id"

'''
舵机中立位置
:type int
:values 整数，单位：微秒（μs）
'''
KEY_CHASSIS_SERVO_NEUTRAL = "chassis.servo_neutral"

'''
舵机脉冲范围
:type int
:values 整数，单位：微秒（μs）
'''
KEY_CHASSIS_SERVO_RANGE = "chassis.servo_range"

'''
加速度
:type float
:values 浮点数，单位：m/s²
'''
KEY_CHASSIS_ACCELERATION = "chassis.acceleration"

'''
减速度
:type float
:values 浮点数，单位：m/s²
'''
KEY_CHASSIS_DECELERATION = "chassis.deceleration"

'''
转向速率
:type float
:values 浮点数，单位：deg/s
'''
KEY_CHASSIS_STEERING_RATE = "chassis.steering_rate"

'''
紧急停止标志
:type bool
:values True - 已触发紧急停止 | False - 正常运行
'''
KEY_CHASSIS_EMERGENCY_STOP_FLAG = "chassis.emergency_stop_flag"

'''底盘运行状态
:type bool
:values True - 底盘运行中 | False - 底盘已停止
'''
KEY_CHASSIS_IS_RUNNING = "chassis.is_running"

'''通信状态标志
:type bool
:values True - 通信正常 | False - 通信异常
'''
KEY_CHASSIS_COMMUNICATION_OK = "chassis.communication_ok"

'''最后一次成功通信时间
:type float
:values 时间戳（秒）
'''
KEY_CHASSIS_LAST_SUCCESS_TIME = "chassis.last_success_time"

'''错误计数
:type int
:values 非负整数
'''
KEY_CHASSIS_ERROR_COUNT = "chassis.error_count"

'''最大错误计数阈值
:type int
:values 非负整数
'''
KEY_CHASSIS_MAX_ERROR_COUNT = "chassis.max_error_count"

'''通信超时时间
:type float
:values 浮点数，单位：秒
'''
KEY_CHASSIS_COMMUNICATION_TIMEOUT = "chassis.communication_timeout"

'''当前转向角度
:type float
:values 浮点数，单位：度
'''
KEY_CHASSIS_CURRENT_STEERING_ANGLE = "chassis.current_steering_angle"

'''目标转向角度
:type float
:values 浮点数，单位：度
'''
KEY_CHASSIS_TARGET_STEERING_ANGLE = "chassis.target_steering_angle"

'''目标运动持续时间
:type float
:values 浮点数，单位：秒
'''
KEY_CHASSIS_TARGET_DURATION = "chassis.target_duration"

'''运动状态
:type str
:values IDLE | MOVING | COMPLETED | ERROR
'''
KEY_CHASSIS_MOTION_STATUS = "chassis.motion_status"

'''运动错误信息
:type dict
:values 包含error_type、error_message和fatal字段的字典
'''
KEY_CHASSIS_MOTION_ERROR = "chassis.motion_error"

'''IMU 传感器数据
:type tuple or None
:values (ax, ay, az, gx, gy, gz) 加速度和陀螺仪数据，或 None
'''
KEY_CHASSIS_IMU_DATA = "chassis.imu_data"

'''电池电压
:type int or None
:values 电池电压，单位：mV，或 None
'''
KEY_CHASSIS_BATTERY_MV = "chassis.battery_mv"

'''传感器轮询是否运行中
:type bool
:values True - 传感器轮询线程运行中 | False - 已停止
'''
KEY_CHASSIS_SENSOR_LOOP_RUNNING = "chassis.sensor_loop_running"


# 状态值枚举
STATE_CHASSIS_IDLE = "IDLE"
STATE_CHASSIS_MOVING = "MOVING"
STATE_CHASSIS_TURNING = "TURNING"
STATE_CHASSIS_BRAKING = "BRAKING"
STATE_CHASSIS_EMERGENCY_STOP = "EMERGENCY_STOP"

ALL_CHASSIS_STATES = [
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
    STATE_CHASSIS_BRAKING,
    STATE_CHASSIS_EMERGENCY_STOP,
]

ChassisState = Literal["IDLE", "MOVING", "TURNING", "BRAKING", "EMERGENCY_STOP"]





# 默认值常量
DEFAULT_WHEELBASE = 0.145           # 默认轴距 (m)
DEFAULT_TRACK_WIDTH = 0.133         # 默认轮距 (m)
DEFAULT_WHEEL_DIAMETER = 0.067      # 默认车轮直径 (m)
DEFAULT_MAX_LINEAR_SPEED = 0.6      # 默认最大线速度 (m/s)
DEFAULT_MAX_ANGULAR_SPEED = 1.0     # 默认最大角速度 (rad/s)
DEFAULT_MAX_STEERING_ANGLE = 29.0   # 默认最大转向角度 (deg)
DEFAULT_ACCELERATION = 0.5          # 默认加速度 (m/s²)
DEFAULT_DECELERATION = 0.8          # 默认减速度 (m/s²)
DEFAULT_STEERING_RATE = 30.0        # 默认转向速率 (deg/s)
DEFAULT_SERVO_NEUTRAL = 1500        # 默认舵机中立位置 (μs)
DEFAULT_SERVO_RANGE = 1000          # 默认舵机脉冲范围 (μs)


# 运动状态值枚举
STATE_CHASSIS_MOTION_IDLE = "IDLE"
STATE_CHASSIS_MOTION_MOVING = "MOVING"
STATE_CHASSIS_MOTION_COMPLETED = "COMPLETED"
STATE_CHASSIS_MOTION_ERROR = "ERROR"

ALL_CHASSIS_MOTION_STATES = [
    STATE_CHASSIS_MOTION_IDLE,
    STATE_CHASSIS_MOTION_MOVING,
    STATE_CHASSIS_MOTION_COMPLETED,
    STATE_CHASSIS_MOTION_ERROR,
]

ChassisMotionState = Literal["IDLE", "MOVING", "COMPLETED", "ERROR"]


# ============ 里程计状态键 ============

'''
里程计位置 X
:type float
:values 浮点数，单位：m
'''
KEY_CHASSIS_ODOM_X = "chassis.odom.x"

'''
里程计位置 Y
:type float
:values 浮点数，单位：m
'''
KEY_CHASSIS_ODOM_Y = "chassis.odom.y"

'''
里程计航向角
:type float
:values 浮点数，单位：rad
'''
KEY_CHASSIS_ODOM_YAW = "chassis.odom.yaw"

'''
里程计当前线速度
:type float
:values 浮点数，单位：m/s
'''
KEY_CHASSIS_ODOM_LINEAR_SPEED = "chassis.odom.linear_speed"

'''
里程计当前角速度
:type float
:values 浮点数，单位：rad/s
'''
KEY_CHASSIS_ODOM_ANGULAR_SPEED = "chassis.odom.angular_speed"

'''
里程计线速度校正因子
:type float
:values 浮点数，默认 1.0
'''
KEY_CHASSIS_LINEAR_CORRECTION = "chassis.odom.linear_correction_factor"

'''
里程计角速度校正因子
:type float
:values 浮点数，默认 1.0
'''
KEY_CHASSIS_ANGULAR_CORRECTION = "chassis.odom.angular_correction_factor"

'''
运动学类型
:type str
:values "ackermann" | "quadruped"
'''
KEY_CHASSIS_KINEMATICS_TYPE = "chassis.kinematics_type"

'''
当前预制动作
:type str
:values 预制动作名称或空字符串（见 events.py ACTION_* 常量）
'''
KEY_CHASSIS_PRESET_ACTION = "chassis.preset_action"
