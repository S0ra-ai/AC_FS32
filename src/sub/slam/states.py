'''
:brief SLAM 模块私有状态键定义
:desc 定义 SLAM 模块内部使用的附加状态键

:author Hiwonder
:date 2025/01/15
:version 1.1.0
:history
    1.1.0 - 2026/03/19
        :brief 新增 SLAM 模式状态键
    1.0.0 - 2025/01/15
        :brief 初始创建
'''

'''
SLAM 运行模式
:type str
:values "local" | "remote" | "hybrid"
'''
KEY_SLAM_MODE = "slam.mode"

'''
SLAM 位置 X 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_SLAM_POSITION_X = "slam.position.x"

'''
SLAM 位置 Y 坐标
:type float
:values 浮点数，单位：米 (m)
'''
KEY_SLAM_POSITION_Y = "slam.position.y"

'''
SLAM 位置偏航角
:type float
:values 浮点数，单位：弧度 (rad)
'''
KEY_SLAM_POSITION_YAW = "slam.position.yaw"

'''
SLAM 运行状态
:type bool
:values True - SLAM 正在运行 | False - SLAM 已停止
'''
KEY_SLAM_RUNNING = "slam.running"

'''
当前地图 ID
:type str
:values 地图唯一标识符
'''
KEY_SLAM_MAP_ID = "slam.map_id"

'''
地图分辨率
:type float
:values 浮点数，单位：米/格 (m/cell)
'''
KEY_SLAM_MAP_RESOLUTION = "slam.map.resolution"

'''
地图数据在 DataBuffer 中的 ID
:type str
:values DataBuffer 数据 ID，用于获取栅格数据
'''
KEY_SLAM_MAP_DATA_ID = "slam.map.data_id"

'''
地图更新计数
:type int
:values 累计更新的栅格数量
'''
KEY_SLAM_UPDATE_COUNT = "slam.update_count"

'''
SLAM 位姿 X 坐标（跨模块可见）
:type float
:values 浮点数，单位：米 (m)
'''
KEY_SLAM_POSE_X = "slam.pose_x"

'''
SLAM 位姿 Y 坐标（跨模块可见）
:type float
:values 浮点数，单位：米 (m)
'''
KEY_SLAM_POSE_Y = "slam.pose_y"

'''
SLAM 航向角（跨模块可见）
:type float
:values 浮点数，单位：弧度 (rad)
'''
KEY_SLAM_POSE_YAW = "slam.pose_yaw"
