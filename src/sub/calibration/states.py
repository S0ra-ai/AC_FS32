'''
:brief 校准模块状态键定义
:desc 定义校准模块在 StateStore 中使用的所有状态键。

:author Hiwonder
:date 2025/01/15
:version 1.0.0
:history
    1.0.0 - 2025/01/15
        :brief 初始创建
'''

'''
校准是否正在运行
:type bool
:values True=运行中, False=空闲
'''
KEY_CALIBRATION_RUNNING = "calibration.running"

'''
当前校准类型
:type str
:values "linear", "angular", "servo", ""
'''
KEY_CALIBRATION_TYPE = "calibration.type"

'''
校准进度描述
:type str
:values 进度文本信息
'''
KEY_CALIBRATION_PROGRESS = "calibration.progress"

'''
最近一次校准结果
:type dict
:values {"type": str, "correction_factor": float, "success": bool, "message": str}
'''
KEY_CALIBRATION_RESULT = "calibration.result"

'''
舵机校准当前位置
:type int
:values PWM 脉宽值 (500-2500 μs)
'''
KEY_CALIBRATION_SERVO_POSITION = "calibration.servo.position"


__all__ = [
    "KEY_CALIBRATION_RUNNING",
    "KEY_CALIBRATION_TYPE",
    "KEY_CALIBRATION_PROGRESS",
    "KEY_CALIBRATION_RESULT",
    "KEY_CALIBRATION_SERVO_POSITION",
]
