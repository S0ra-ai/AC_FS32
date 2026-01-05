'''
:brief 状态定义模块
:desc 定义系统中使用的状态键，包括激光雷达、环境建模、避障层、视觉融合和融合结果等模块的状态
'''

# 感知融合模块的状态键定义

# 激光雷达状态
KEY_LIDAR_ENABLED = "perception.lidar.enabled"
KEY_LIDAR_STATUS = "perception.lidar.status"
KEY_LIDAR_CONFIG = "perception.lidar.config"
KEY_LIDAR_LAST_SCAN = "perception.lidar.last_scan"

# 环境建模状态
KEY_MAP_ENABLED = "perception.map.enabled"
KEY_MAP_STATUS = "perception.map.status"
KEY_MAP_LAST_UPDATE = "perception.map.last_update"
KEY_MAP_CURRENT_ID = "perception.map.current_id"

# 避障层状态
KEY_OBSTACLE_LAYER_ENABLED = "perception.obstacle_layer.enabled"
KEY_OBSTACLE_LAYER_LAST_UPDATE = "perception.obstacle_layer.last_update"
KEY_OBSTACLE_LAYER_COUNT = "perception.obstacle_layer.count"
KEY_OBSTACLE_LAYER_STATUS = "perception.obstacle_layer.status"

# 视觉融合状态
KEY_VISION_ENABLED = "perception.vision.enabled"
KEY_VISION_STATUS = "perception.vision.status"
KEY_VISION_LAST_FRAME = "perception.vision.last_frame"

# 融合结果状态
KEY_FUSION_ENABLED = "perception.fusion.enabled"
KEY_FUSION_STATUS = "perception.fusion.status"
KEY_FUSION_LAST_RESULT = "perception.fusion.last_result"
KEY_FUSION_CONFIDENCE = "perception.fusion.confidence"

# 状态值常量
STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_ERROR = "error"
STATUS_STANDBY = "standby"

# 障碍物类型
OBSTACLE_TYPE_STATIC = "static"
OBSTACLE_TYPE_DYNAMIC = "dynamic"
OBSTACLE_TYPE_UNKNOWN = "unknown"

# 地图类型
MAP_TYPE_2D_OCCUPANCY = "2d_occupancy"
MAP_TYPE_3D_POINT_CLOUD = "3d_point_cloud"
MAP_TYPE_SEMANTIC = "semantic"
