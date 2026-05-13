"""
:brief QR 码检测模块状态键定义
:desc 定义 QR 码检测模块使用的状态键

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
"""

"""
QR 码检测是否激活
:type bool
:values True / False
"""
KEY_QR_DETECTION_ACTIVE = "qr_detector.active"

"""
最近一次检测到的 QR 码内容
:type str
:values 解码字符串，未检测到时为 ""
"""
KEY_QR_LAST_DATA = "qr_detector.last_data"

"""
累计检测到 QR 码的次数
:type int
:values 非负整数
"""
KEY_QR_DETECTION_COUNT = "qr_detector.detection_count"
