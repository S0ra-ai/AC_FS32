'''
:brief 遥控控制模块状态键定义
:desc 定义遥控控制模块使用的所有状态键

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''

'''
遥控是否激活
:type bool
:values True - 遥控激活 | False - 遥控未激活
'''
KEY_TELEOP_ACTIVE = "teleop.active"

'''
遥控输入模式
:type str
:values "usb_gamepad" | "stm32" | "none"
'''
KEY_TELEOP_MODE = "teleop.mode"

'''
速度缩放比例
:type float
:values 0.0 ~ 1.0
'''
KEY_TELEOP_SPEED_SCALE = "teleop.speed_scale"

'''
遥控设备名称
:type str
:values 设备名称字符串，如 "Xbox Controller"
'''
KEY_TELEOP_DEVICE = "teleop.device"
