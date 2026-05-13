"""
:brief 目标追踪模块状态键定义
:desc 定义目标追踪模块使用的状态键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

"""
目标追踪当前目标颜色
:type str
:values 颜色名称，如 "red"、"green"
"""
KEY_TRACKING_TARGET_COLOR = "object_tracking.target_color"

"""
目标追踪丢失计数
:type int
:values 连续丢失帧数
"""
KEY_TRACKING_LOST_COUNT = "object_tracking.lost_count"

"""
目标追踪目标位置 X（归一化）
:type float
:values 0.0-1.0
"""
KEY_TRACKING_TARGET_X = "object_tracking.target_x"

"""
目标追踪目标位置 Y（归一化）
:type float
:values 0.0-1.0
"""
KEY_TRACKING_TARGET_Y = "object_tracking.target_y"

"""
目标追踪目标面积（归一化）
:type float
:values 0.0-1.0
"""
KEY_TRACKING_TARGET_AREA = "object_tracking.target_area"
