'''
:brief 校准模块状态键定义
:desc 定义校准模块在 StateStore 中使用的所有状态键。

:author Hiwonder
:date 2025/01/15
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 新增硬件设备校准状态键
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


# ============ 硬件设备校准状态键 ============

'''
硬件校准是否正在运行
:type bool
:values True=运行中, False=空闲
'''
KEY_HW_CALIBRATION_RUNNING = "calibration.hw.running"

'''
当前硬件校准设备类型
:type str
:values "imu", "camera", "lidar", ""
'''
KEY_HW_CALIBRATION_DEVICE = "calibration.hw.device"

'''
硬件校准进度
:type int
:values 0-100
'''
KEY_HW_CALIBRATION_PROGRESS = "calibration.hw.progress"

'''
IMU 校准状态
:type bool
:values True=已校准, False=未校准
'''
KEY_HW_IMU_CALIBRATED = "calibration.hw.imu.calibrated"

'''
摄像头校准状态
:type bool
:values True=已校准, False=未校准
'''
KEY_HW_CAMERA_CALIBRATED = "calibration.hw.camera.calibrated"

'''
LiDAR 校准状态
:type bool
:values True=已校准, False=未校准
'''
KEY_HW_LIDAR_CALIBRATED = "calibration.hw.lidar.calibrated"


__all__ = [
    "KEY_CALIBRATION_RUNNING",
    "KEY_CALIBRATION_TYPE",
    "KEY_CALIBRATION_PROGRESS",
    "KEY_CALIBRATION_RESULT",
    "KEY_CALIBRATION_SERVO_POSITION",
    "KEY_HW_CALIBRATION_RUNNING",
    "KEY_HW_CALIBRATION_DEVICE",
    "KEY_HW_CALIBRATION_PROGRESS",
    "KEY_HW_IMU_CALIBRATED",
    "KEY_HW_CAMERA_CALIBRATED",
    "KEY_HW_LIDAR_CALIBRATED",
]
