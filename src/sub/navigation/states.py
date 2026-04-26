'''
:brief 导航模块私有状态键定义
:desc 定义导航模块内部使用的附加状态键

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''

'''
当前路径航点数量
:type int
:values 非负整数
'''
KEY_NAV_PATH_LENGTH = "navigation.path.length"

'''
当前航点索引
:type int
:values 非负整数
'''
KEY_NAV_CURRENT_WAYPOINT = "navigation.path.current_waypoint"

'''
到目标的剩余距离
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_DISTANCE_REMAINING = "navigation.distance_remaining"

'''
导航恢复尝试次数
:type int
:values 非负整数
'''
KEY_NAV_RECOVERY_ATTEMPTS = "navigation.recovery.attempts"

'''
导航控制循环运行状态
:type bool
:values True - 控制循环正在运行 | False - 已停止
'''
KEY_NAV_CONTROL_RUNNING = "navigation.control.running"

'''
导航位姿 X 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_POSE_X = "nav.pose_x"

'''
导航位姿 Y 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_POSE_Y = "nav.pose_y"

'''
导航航向角
:type float
:values 浮点数，单位：弧度 (rad)
'''
KEY_NAV_POSE_YAW = "nav.pose_yaw"

'''
动态障碍物数量
:type int
:values 非负整数
'''
KEY_NAV_DYNAMIC_OBSTACLE_COUNT = "navigation.dynamic_obstacles.count"

'''
导航最近失败原因
:type str
:values 简短机器可读原因
'''
KEY_NAV_LAST_FAILURE_REASON = "navigation.failure.reason"
