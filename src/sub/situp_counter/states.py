'''
:brief 仰卧起坐计数状态键定义

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

'''
仰卧起坐计数是否激活
:type bool
:values True/False
'''
KEY_SITUP_ACTIVE = "situp_counter.active"

'''
当前仰卧起坐计数
:type int
:values 非负整数
'''
KEY_SITUP_COUNT = "situp_counter.count"

'''
当前状态
:type str
:values "init" / "up" / "down" / "stopped" / "idle"
'''
KEY_SITUP_STATE = "situp_counter.state"

'''
检测到的人体方向
:type str
:values "left" / "right" / "unknown"
'''
KEY_SITUP_DIRECTION = "situp_counter.direction"

'''
是否已完成初始化（检测到人体并确定方向）
:type bool
:values True/False
'''
KEY_SITUP_INITIALIZED = "situp_counter.initialized"

'''
已处理帧数
:type int
:values 非负整数
'''
KEY_SITUP_FRAME_COUNT = "situp_counter.frame_count"
