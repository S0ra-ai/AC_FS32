'''
:brief 巡线模块状态键定义
:desc 定义巡线模块使用的状态键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''

'''
巡线目标颜色
:type str
:values 颜色名称，如 "black"、"red"
'''
KEY_LINE_TARGET_COLOR = "line_following.target_color"

'''
巡线偏移量（归一化）
:type float
:values -1.0 到 1.0，负值表示偏左，正值表示偏右
'''
KEY_LINE_OFFSET = "line_following.offset"

'''
巡线是否检测到线
:type bool
:values True - 检测到线 | False - 未检测到
'''
KEY_LINE_DETECTED = "line_following.detected"

'''
巡线丢失计数
:type int
:values 连续未检测到线的帧数
'''
KEY_LINE_LOST_COUNT = "line_following.lost_count"
