'''
:brief 导航模块状态键定义
:desc 定义 LiDAR、障碍物检测、SLAM、导航等状态

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''


'''
LiDAR 扫描状态
:type bool
:values True - LiDAR 正在扫描 | False - LiDAR 未扫描
'''
KEY_NAV_LIDAR_SCANNING = "navigation.lidar.scanning"

'''
LiDAR 工作模式
:type int
:values 0 - 禁用 | 1 - 避障 | 2 - 跟随 | 3 - 巡逻
'''
KEY_NAV_LIDAR_MODE = "navigation.lidar.mode"

'''
障碍物检测状态
:type bool
:values True - 检测到障碍物 | False - 未检测到障碍物
'''
KEY_NAV_OBSTACLE_DETECTED = "navigation.obstacle.detected"

'''
最近障碍物距离
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_OBSTACLE_DISTANCE = "navigation.obstacle.distance"

'''
SLAM 激活状态
:type bool
:values True - SLAM 已激活 | False - SLAM 未激活
'''
KEY_NAV_SLAM_ACTIVE = "navigation.slam.active"

'''
SLAM 地图就绪状态
:type bool
:values True - 地图已就绪 | False - 地图未就绪
'''
KEY_NAV_SLAM_MAP_READY = "navigation.slam.map_ready"

'''
导航状态
:type str
:values "IDLE" | "NAVIGATING" | "REACHED" | "FAILED"
'''
KEY_NAV_STATUS = "navigation.status"

'''
导航目标 X 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_GOAL_X = "navigation.goal.x"

'''
导航目标 Y 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_NAV_GOAL_Y = "navigation.goal.y"

'''
导航目标偏航角
:type float
:values 浮点数，单位：弧度 (rad)
'''
KEY_NAV_GOAL_YAW = "navigation.goal.yaw"
