'''
:brief 视觉模块状态键定义
:desc 定义目标追踪、YOLO 检测、手势识别、巡线等视觉相关状态

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''


'''
视觉追踪激活状态
:type bool
:values True - 追踪已激活 | False - 追踪未激活
'''
KEY_VISION_TRACKING_ACTIVE = "vision.tracking.active"

'''
当前追踪目标类型
:type str
:values "color" | "object" | "line"
'''
KEY_VISION_TRACKING_TARGET_TYPE = "vision.tracking.target_type"

'''
当前追踪目标值
:type str
:values 目标值，如颜色名称 "red"、类别名 "person" 等
'''
KEY_VISION_TRACKING_TARGET_VALUE = "vision.tracking.target_value"

'''
YOLO 检测激活状态
:type bool
:values True - YOLO 检测已激活 | False - YOLO 检测未激活
'''
KEY_VISION_YOLO_ACTIVE = "vision.yolo.active"

'''
YOLO 模型加载状态
:type bool
:values True - 模型已加载 | False - 模型未加载
'''
KEY_VISION_YOLO_MODEL_LOADED = "vision.yolo.model_loaded"

'''
手势识别激活状态
:type bool
:values True - 手势识别已激活 | False - 手势识别未激活
'''
KEY_VISION_GESTURE_ACTIVE = "vision.gesture.active"

'''
巡线激活状态
:type bool
:values True - 巡线已激活 | False - 巡线未激活
'''
KEY_VISION_LINE_FOLLOWING_ACTIVE = "vision.line_following.active"
