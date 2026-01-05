'''底盘控制模块状态键定义

该文件定义了底盘控制模块中使用的所有状态键和常量，用于在状态存储中存储和检索底盘相关信息。

:author yy
:date 2026/1/5
:version 0.1.1
:history
    0.1.1 - 2026/1/5
        :brief 增加通信状态和错误处理相关的状态键
    0.1.0 - 2026/1/5
        :brief First Commit
'''

# 底盘状态键
KEY_CHASSIS_STATE = "chassis.state"  # 底盘当前状态

# 状态值定义
STATE_CHASSIS_IDLE = "IDLE"  # 空闲状态
STATE_CHASSIS_MOVING = "MOVING"  # 移动状态
STATE_CHASSIS_TURNING = "TURNING"  # 转向状态
STATE_CHASSIS_BRAKING = "BRAKING"  # 制动状态
STATE_CHASSIS_EMERGENCY_STOP = "EMERGENCY_STOP"  # 紧急停止状态

# 所有状态列表
ALL_CHASSIS_STATES = [
    STATE_CHASSIS_IDLE,
    STATE_CHASSIS_MOVING,
    STATE_CHASSIS_TURNING,
    STATE_CHASSIS_BRAKING,
    STATE_CHASSIS_EMERGENCY_STOP,
]  # 包含底盘所有可能状态的列表

# 速度相关键
KEY_CHASSIS_CURRENT_LINEAR_SPEED = "chassis.current_linear_speed"  # 当前线速度 (m/s)
KEY_CHASSIS_CURRENT_ANGULAR_SPEED = "chassis.current_angular_speed"  # 当前角速度 (rad/s)
KEY_CHASSIS_TARGET_LINEAR_SPEED = "chassis.target_linear_speed"  # 目标线速度 (m/s)
KEY_CHASSIS_TARGET_ANGULAR_SPEED = "chassis.target_angular_speed"  # 目标角速度 (rad/s)

# 底盘物理参数配置键
KEY_CHASSIS_WHEELBASE = "chassis.wheelbase"  # 轴距 (m)
KEY_CHASSIS_TRACK_WIDTH = "chassis.track_width"  # 轮距 (m)
KEY_CHASSIS_WHEEL_DIAMETER = "chassis.wheel_diameter"  # 车轮直径 (m)
KEY_CHASSIS_MAX_LINEAR_SPEED = "chassis.max_linear_speed"  # 最大线速度 (m/s)
KEY_CHASSIS_MAX_ANGULAR_SPEED = "chassis.max_angular_speed"  # 最大角速度 (rad/s)
KEY_CHASSIS_MAX_STEERING_ANGLE = "chassis.max_steering_angle"  # 最大转向角度 (deg)

# 电机映射键
KEY_CHASSIS_LEFT_REAR_MOTOR_ID = "chassis.left_rear_motor_id"  # 左后电机ID
KEY_CHASSIS_RIGHT_REAR_MOTOR_ID = "chassis.right_rear_motor_id"  # 右后电机ID

# 舵机参数键
KEY_CHASSIS_STEERING_SERVO_ID = "chassis.steering_servo_id"  # 转向舵机ID
KEY_CHASSIS_SERVO_NEUTRAL = "chassis.servo_neutral"  # 舵机中立位置 (μs)
KEY_CHASSIS_SERVO_RANGE = "chassis.servo_range"  # 舵机脉冲范围 (μs)

# 控制参数键
KEY_CHASSIS_ACCELERATION = "chassis.acceleration"  # 加速度 (m/s²)
KEY_CHASSIS_DECELERATION = "chassis.deceleration"  # 减速度 (m/s²)
KEY_CHASSIS_STEERING_RATE = "chassis.steering_rate"  # 转向速率 (deg/s)

# 控制标志键
KEY_CHASSIS_EMERGENCY_STOP_FLAG = "chassis.emergency_stop_flag"  # 紧急停止标志
KEY_CHASSIS_IS_RUNNING = "chassis.is_running"  # 底盘是否运行标志

# 通信状态键
KEY_CHASSIS_COMMUNICATION_OK = "chassis.communication_ok"  # 通信状态标志
KEY_CHASSIS_LAST_SUCCESS_TIME = "chassis.last_success_time"  # 最后一次成功通信时间
KEY_CHASSIS_ERROR_COUNT = "chassis.error_count"  # 错误计数
KEY_CHASSIS_MAX_ERROR_COUNT = "chassis.max_error_count"  # 最大错误计数
KEY_CHASSIS_COMMUNICATION_TIMEOUT = "chassis.communication_timeout"  # 通信超时时间 (秒)