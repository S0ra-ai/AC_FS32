'''
:brief 感知融合状态键定义
:desc 定义激光雷达、环境建模、避障层、视觉融合等模块的状态键

:author slt
:date 2026/01/10
:version 1.0.0
:history
    1.0.0 - 2026/01/10
        :brief 初始版本
'''

# 感知融合模块的状态键定义

# 激光雷达状态
'''
激光雷达启用状态
:type bool
:values True - 激光雷达已启用 | False - 激光雷达未启用
'''
KEY_LIDAR_ENABLED = "perception.lidar.enabled"

'''
激光雷达状态
:type str
:values idle - 激光雷达未运行 | running - 激光雷达正在运行 | error - 激光雷达发生错误
'''
KEY_LIDAR_STATUS = "perception.lidar.status"

'''
激光雷达配置状态
:type dict
:values 包含激光雷达的配置参数，如扫描频率、范围、分辨率等
'''
KEY_LIDAR_CONFIG = "perception.lidar.config"

'''
激光雷达最近扫描状态
:type np.ndarray
:values 包含最近一次激光雷达扫描的点云数据
'''
KEY_LIDAR_LAST_SCAN = "perception.lidar.last_scan"

# 环境建模状态
'''
环境建模启用状态
:type bool
:values True - 环境建模已启用 | False - 环境建模未启用
'''
KEY_MAP_ENABLED = "perception.map.enabled"

'''
环境建模状态
:type str
:values idle - 环境建模未运行 | running - 环境建模正在运行 | error - 环境建模发生错误
'''
KEY_MAP_STATUS = "perception.map.status"

'''
环境建模最近更新状态
:type float
:values 记录最近一次环境建模更新的时间戳
'''
KEY_MAP_LAST_UPDATE = "perception.map.last_update"

'''
环境建模当前地图 ID 状态
:type str
:values 记录当前正在使用的环境建模地图的 ID
'''
KEY_MAP_CURRENT_ID = "perception.map.current_id"

# 避障层状态
'''
避障层启用状态
:type bool
:values True - 避障层已启用 | False - 避障层未启用
'''
KEY_OBSTACLE_LAYER_ENABLED = "perception.obstacle_layer.enabled"

'''
避障层最近更新状态
:type float
:values 记录最近一次避障层更新的时间戳
'''
KEY_OBSTACLE_LAYER_LAST_UPDATE = "perception.obstacle_layer.last_update"

'''
避障层障碍物计数状态
:type int
:values 记录当前避障层检测到的障碍物数量
'''
KEY_OBSTACLE_LAYER_COUNT = "perception.obstacle_layer.count"

'''
避障层状态
:type str
:values idle - 避障层未运行 | running - 避障层正在运行 | error - 避障层发生错误
''' 
KEY_OBSTACLE_LAYER_STATUS = "perception.obstacle_layer.status"

# 视觉融合状态
'''
视觉融合启用状态
:type bool
:values True - 视觉融合已启用 | False - 视觉融合未启用
'''
KEY_VISION_ENABLED = "perception.vision.enabled"

'''
视觉融合状态
:type str
:values idle - 视觉融合未运行 | running - 视觉融合正在运行 | error - 视觉融合发生错误
'''
KEY_VISION_STATUS = "perception.vision.status"

'''
视觉融合最近帧状态
:type np.ndarray
:values 包含最近一次视觉融合处理的图像帧
'''
KEY_VISION_LAST_FRAME = "perception.vision.last_frame"

# 融合结果状态
'''
融合结果启用状态
:type bool
:values True - 融合结果已启用 | False - 融合结果未启用
'''
KEY_FUSION_ENABLED = "perception.fusion.enabled"

'''
融合结果状态
:type str
:values idle - 融合结果未运行 | running - 融合结果正在运行 | error - 融合结果发生错误
'''
KEY_FUSION_STATUS = "perception.fusion.status"

'''
融合结果最近结果状态
:type np.ndarray
:values 包含最近一次融合结果的输出数据
'''
KEY_FUSION_LAST_RESULT = "perception.fusion.last_result"

'''
融合结果置信度状态
:type float
:values 记录最近一次融合结果的置信度（0-1之间的浮点数）
'''
KEY_FUSION_CONFIDENCE = "perception.fusion.confidence"

# 状态值常量
'''
系统空闲状态
:type str
:values idle - 系统未运行 | running - 系统正在运行 | error - 系统发生错误 | standby - 系统待机
'''
STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_ERROR = "error"
STATUS_STANDBY = "standby"

# 障碍物类型
'''
障碍物类型状态
:type str
:values static - 静态障碍物 | dynamic - 动态障碍物 | unknown - 未知障碍物
'''
OBSTACLE_TYPE_STATIC = "static"
OBSTACLE_TYPE_DYNAMIC = "dynamic"
OBSTACLE_TYPE_UNKNOWN = "unknown"

# 地图类型
'''
地图类型状态
:type str
:values 2d_occupancy - 2D 占用网格地图 | 3d_point_cloud - 3D 点云地图 | semantic - 语义地图
'''
MAP_TYPE_2D_OCCUPANCY = "2d_occupancy"
MAP_TYPE_3D_POINT_CLOUD = "3d_point_cloud"
MAP_TYPE_SEMANTIC = "semantic"
