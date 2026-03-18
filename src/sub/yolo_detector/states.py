'''
:brief YOLO 检测模块状态键定义
:desc 定义 YOLO 目标检测模块使用的状态键

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''

'''
YOLO 最近一次检测目标数量
:type int
:values 非负整数
'''
KEY_YOLO_DETECTION_COUNT = "yolo_detector.detection_count"

'''
YOLO 推理耗时（毫秒）
:type float
:values 正浮点数
'''
KEY_YOLO_INFERENCE_TIME_MS = "yolo_detector.inference_time_ms"

'''
YOLO 已处理帧数
:type int
:values 非负整数
'''
KEY_YOLO_FRAME_COUNT = "yolo_detector.frame_count"
