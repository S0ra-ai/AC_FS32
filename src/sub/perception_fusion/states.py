"""
:brief 感知融合状态键定义
:desc 定义感知融合模块的状态键，包括融合状态、对象计数、最近障碍物信息等

:author Hiwonder
:date 2025/01/15
:version 2.0.0
:history
    2.0.0 - 2025/01/15
        :brief 重构状态键，面向融合感知场景
    1.0.0 - 2026/01/10
        :brief 初始版本
"""

# ============ 融合状态 ============

"""
感知融合启用状态
:type bool
:values True - 融合已启用 | False - 融合未启用
"""
KEY_FUSION_ACTIVE = "perception_fusion.active"

"""
融合对象计数
:type int
:values 当前融合跟踪中的对象数量
"""
KEY_FUSION_OBJECT_COUNT = "perception_fusion.object_count"

"""
最近障碍物距离
:type float
:values 最近障碍物的距离 (m)，无障碍物时为 -1.0
"""
KEY_FUSION_NEAREST_DISTANCE = "perception_fusion.nearest_distance"

"""
最近障碍物角度
:type float
:values 最近障碍物的方位角 (rad)
"""
KEY_FUSION_NEAREST_ANGLE = "perception_fusion.nearest_angle"

"""
融合循环频率
:type float
:values 实际融合循环频率 (Hz)
"""
KEY_FUSION_RATE_ACTUAL = "perception_fusion.rate_actual"

# ============ 避障层状态（保留兼容） ============

"""
避障层启用状态
:type bool
:values True - 避障层已启用 | False - 避障层未启用
"""
KEY_OBSTACLE_LAYER_ENABLED = "perception.obstacle_layer.enabled"

"""
避障层最近更新时间戳
:type float
:values 记录最近一次避障层更新的时间戳
"""
KEY_OBSTACLE_LAYER_LAST_UPDATE = "perception.obstacle_layer.last_update"

"""
避障层障碍物计数
:type int
:values 记录当前避障层检测到的障碍物数量
"""
KEY_OBSTACLE_LAYER_COUNT = "perception.obstacle_layer.count"

# ============ 状态值常量 ============

STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_ERROR = "error"

OBSTACLE_TYPE_STATIC = "static"
OBSTACLE_TYPE_DYNAMIC = "dynamic"
OBSTACLE_TYPE_UNKNOWN = "unknown"

# ============ 机器人位姿状态 ============

"""
融合模块机器人 X 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_FUSION_ROBOT_X = "fusion.robot_x"

"""
融合模块机器人 Y 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_FUSION_ROBOT_Y = "fusion.robot_y"

"""
融合模块机器人航向角
:type float
:values 浮点数，单位：弧度 (rad)
"""
KEY_FUSION_ROBOT_YAW = "fusion.robot_yaw"
