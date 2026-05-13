"""
:brief 定位融合公共状态键
:desc 定义导航和 Monitor 可共用的融合位姿、质量和地图激活状态。

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief 新增定位融合状态键
"""

"""
融合位姿 X 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_LOCALIZATION_POSE_X = "localization.pose.x"

"""
融合位姿 Y 坐标
:type float
:values 浮点数，单位：米 (m)
"""
KEY_LOCALIZATION_POSE_Y = "localization.pose.y"

"""
融合位姿航向角
:type float
:values 浮点数，单位：弧度 (rad)
"""
KEY_LOCALIZATION_POSE_YAW = "localization.pose.yaw"

"""
融合位姿线速度
:type float
:values 浮点数，单位：米/秒 (m/s)
"""
KEY_LOCALIZATION_LINEAR_SPEED = "localization.pose.linear_speed"

"""
融合位姿角速度
:type float
:values 浮点数，单位：弧度/秒 (rad/s)
"""
KEY_LOCALIZATION_ANGULAR_SPEED = "localization.pose.angular_speed"

"""
定位置信度
:type float
:values 0.0-1.0
"""
KEY_LOCALIZATION_CONFIDENCE = "localization.quality.confidence"

"""
定位是否可用于导航
:type bool
:values True - 可用于导航 | False - 不可用于导航
"""
KEY_LOCALIZATION_POSE_VALID = "localization.quality.pose_valid"

"""
定位质量状态
:type str
:values "unavailable" | "degraded" | "valid"
"""
KEY_LOCALIZATION_QUALITY_STATUS = "localization.quality.status"

"""
当前可导航地图是否已通过激活/接受门禁
:type bool
:values True - 已接受/激活 | False - 未确认
"""
KEY_LOCALIZATION_MAP_ACCEPTED = "localization.map.accepted"

"""
当前定位关联的地图 ID
:type str
:values 地图唯一标识符
"""
KEY_LOCALIZATION_ACTIVE_MAP_ID = "localization.map.active_id"

"""
定位状态最后更新时间
:type float
:values Unix 时间戳
"""
KEY_LOCALIZATION_UPDATED_AT = "localization.updated_at"

"""
定位不可用或降级原因
:type str
:values 简短机器可读原因
"""
KEY_LOCALIZATION_REASON = "localization.quality.reason"

"""
最近一次 scan-to-scan 匹配置信度
:type float
:values 0.0-1.0
"""
KEY_LOCALIZATION_SCAN_MATCH_CONFIDENCE = "localization.scan_match.confidence"

"""
最近一次 scan-to-scan 匹配局部 X 增量
:type float
:values 浮点数，单位：米 (m)
"""
KEY_LOCALIZATION_SCAN_MATCH_DX = "localization.scan_match.dx"

"""
最近一次 scan-to-scan 匹配局部 Y 增量
:type float
:values 浮点数，单位：米 (m)
"""
KEY_LOCALIZATION_SCAN_MATCH_DY = "localization.scan_match.dy"

"""
最近一次 scan-to-scan 匹配航向增量
:type float
:values 浮点数，单位：弧度 (rad)
"""
KEY_LOCALIZATION_SCAN_MATCH_DYAW = "localization.scan_match.dyaw"
