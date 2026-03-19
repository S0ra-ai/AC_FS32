'''
:brief 跌倒检测状态键定义

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

'''
跌倒检测是否激活
:type bool
:values True/False
'''
KEY_FALL_DETECTION_ACTIVE = "fall_detection.active"

'''
是否检测到跌倒
:type bool
:values True/False
'''
KEY_FALL_DETECTED = "fall_detection.detected"

'''
已处理帧数
:type int
:values 非负整数
'''
KEY_FALL_DETECTION_FRAME_COUNT = "fall_detection.frame_count"

'''
当前关键点平均Y坐标 (归一化)
:type float
:values 0.0-1.0
'''
KEY_FALL_AVG_HEIGHT = "fall_detection.avg_height"
