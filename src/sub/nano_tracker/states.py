'''
:brief NanoTrack 目标追踪模块状态键定义
:desc 定义 NanoTrack 模块使用的所有状态键、默认值和状态枚举

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''
from typing import Literal


# ============ 状态键 ============

'''
追踪是否激活
:type bool
:values True - 追踪中 | False - 未激活
'''
KEY_NANO_TRACKER_ACTIVE = "nano_tracker.active"

'''
追踪状态
:type str
:values idle | tracking | lost
'''
KEY_NANO_TRACKER_STATE = "nano_tracker.state"

'''
目标中心 X 坐标（归一化）
:type float
:values 0.0 ~ 1.0
'''
KEY_NANO_TRACKER_TARGET_X = "nano_tracker.target_x"

'''
目标中心 Y 坐标（归一化）
:type float
:values 0.0 ~ 1.0
'''
KEY_NANO_TRACKER_TARGET_Y = "nano_tracker.target_y"

'''
目标宽度（归一化）
:type float
:values 0.0 ~ 1.0
'''
KEY_NANO_TRACKER_TARGET_WIDTH = "nano_tracker.target_width"

'''
目标高度（归一化）
:type float
:values 0.0 ~ 1.0
'''
KEY_NANO_TRACKER_TARGET_HEIGHT = "nano_tracker.target_height"

'''
连续丢失帧数
:type int
:values >= 0
'''
KEY_NANO_TRACKER_LOST_COUNT = "nano_tracker.lost_count"

'''
已追踪帧数
:type int
:values >= 0
'''
KEY_NANO_TRACKER_FRAME_COUNT = "nano_tracker.frame_count"


# ============ 状态值枚举 ============

STATE_IDLE = "idle"
STATE_TRACKING = "tracking"
STATE_LOST = "lost"

ALL_NANO_TRACKER_STATES = [
    STATE_IDLE,
    STATE_TRACKING,
    STATE_LOST,
]

NanoTrackerState = Literal["idle", "tracking", "lost"]


# ============ 默认值常量 ============

DEFAULT_MAX_LOST_FRAMES = 30          # 连续丢失多少帧后判定丢失
DEFAULT_MAX_LINEAR_SPEED = 0.2        # 最大线速度 (m/s)
DEFAULT_MAX_ANGULAR_SPEED = 1.0       # 最大角速度 (rad/s)
DEFAULT_ANGULAR_DEAD_ZONE = 20        # 角度死区 (px)
DEFAULT_TARGET_AREA_RATIO = 0.15      # 目标面积占比（用于距离估算）
