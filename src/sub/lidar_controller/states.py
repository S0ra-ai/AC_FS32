"""
:brief LiDAR 控制器状态键定义
:desc 定义 LiDAR 控制器子模块使用的所有状态键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

"""
LiDAR 控制器工作模式
:type int
:values 0=禁用, 1=避障, 2=跟随, 3=巡逻
"""
KEY_LIDAR_MODE = "lidar_controller.mode"

"""
LiDAR 控制器运行状态
:type bool
:values True - 运行中 | False - 已停止
"""
KEY_LIDAR_RUNNING = "lidar_controller.running"

"""
最近障碍物距离
:type float
:values 浮点数，单位：m
"""
KEY_LIDAR_NEAREST_DISTANCE = "lidar_controller.nearest_distance"

"""
最近障碍物方位角
:type float
:values 浮点数，单位：度
"""
KEY_LIDAR_NEAREST_ANGLE = "lidar_controller.nearest_angle"

"""
是否检测到障碍物
:type bool
:values True - 有障碍物 | False - 无障碍物
"""
KEY_LIDAR_OBSTACLE_PRESENT = "lidar_controller.obstacle_present"
