'''
:brief 人员跟随模块状态键定义
:desc 定义人员跟随模块使用的所有状态键、默认值和状态枚举

:author AI
:date 2026/03/18
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 新增 CONFIRMING / CONFIRMING_LOST 状态
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from typing import Literal


# ============ 状态键 ============

'''
跟随状态
:type str
:values idle | searching | confirming | following | lost | confirming_lost
'''
KEY_PERSON_FOLLOWER_STATE = "person_follower.state"

'''
到目标的距离
:type float
:values 浮点数，单位：m
'''
KEY_PERSON_FOLLOWER_TARGET_DISTANCE = "person_follower.target_distance"

'''
到目标的角度
:type float
:values 浮点数，单位：rad
'''
KEY_PERSON_FOLLOWER_TARGET_ANGLE = "person_follower.target_angle"

'''
是否检测到目标
:type bool
:values True - 已检测到目标 | False - 未检测到
'''
KEY_PERSON_FOLLOWER_TARGET_FOUND = "person_follower.target_found"


# ============ 状态值枚举 ============

STATE_IDLE = "idle"
STATE_SEARCHING = "searching"
STATE_CONFIRMING = "confirming"
STATE_FOLLOWING = "following"
STATE_LOST = "lost"
STATE_CONFIRMING_LOST = "confirming_lost"

ALL_PERSON_FOLLOWER_STATES = [
    STATE_IDLE,
    STATE_SEARCHING,
    STATE_CONFIRMING,
    STATE_FOLLOWING,
    STATE_LOST,
    STATE_CONFIRMING_LOST,
]

PersonFollowerState = Literal[
    "idle", "searching", "confirming", "following", "lost", "confirming_lost"
]


# ============ 默认值常量 ============

DEFAULT_FOLLOW_DISTANCE = 1.0       # 默认跟随距离 (m)
DEFAULT_DISTANCE_TOLERANCE = 0.3    # 默认距离容差 (m)
DEFAULT_MAX_SPEED = 0.3             # 默认最大线速度 (m/s)
DEFAULT_MIN_SPEED = 0.05            # 默认最小线速度 (m/s)
DEFAULT_LOST_TIMEOUT = 5.0          # 默认丢失超时 (s)
DEFAULT_SEARCH_TIMEOUT = 30.0       # 默认搜索超时 (s)
DEFAULT_OBSTACLE_DISTANCE = 0.4     # 默认障碍物安全距离 (m)
DEFAULT_CONFIRM_TIMEOUT = 10.0      # 默认确认超时 (s)
