'''
:brief 手势识别模块状态键定义
:desc 定义手势识别模块使用的状态键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''

'''
当前识别到的手势名称
:type str
:values 手势名称，如 "fist"、"open_palm"、"peace"，无手势时为 ""
'''
KEY_GESTURE_CURRENT = "hand_gesture.current"

'''
当前手势置信度
:type float
:values 0.0-1.0
'''
KEY_GESTURE_CONFIDENCE = "hand_gesture.confidence"

'''
检测到的手数量
:type int
:values 0-2
'''
KEY_GESTURE_HAND_COUNT = "hand_gesture.hand_count"

'''
手势已处理帧数
:type int
:values 非负整数
'''
KEY_GESTURE_FRAME_COUNT = "hand_gesture.frame_count"
