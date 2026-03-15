'''
:brief 硬件抽象层状态键定义
:desc 定义硬件设备的可用性状态和设备ID

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''


'''
摄像头可用性状态
:type bool
:values True - 摄像头可用 | False - 摄像头不可用
'''
KEY_HAL_CAMERA_AVAILABLE = "hal.camera.available"

'''
当前使用的摄像头设备ID
:type int
:values 设备ID，通常从0开始递增
'''
KEY_HAL_CAMERA_DEVICE_ID = "hal.camera.device_id"

'''
麦克风可用性状态
:type bool
:values True - 麦克风可用 | False - 麦克风不可用
'''
KEY_HAL_MICROPHONE_AVAILABLE = "hal.microphone.available"

'''
当前使用的麦克风设备ID
:type int
:values 设备ID，通常从0开始递增
'''
KEY_HAL_MICROPHONE_DEVICE_ID = "hal.microphone.device_id"

'''
扬声器可用性状态
:type bool
:values True - 扬声器可用 | False - 扬声器不可用
'''
KEY_HAL_SPEAKER_AVAILABLE = "hal.speaker.available"

'''
当前使用的扬声器设备ID
:type int
:values 设备ID，通常从0开始递增
'''
KEY_HAL_SPEAKER_DEVICE_ID = "hal.speaker.device_id"

'''
电机驱动器可用性状态
:type bool
:values True - 电机驱动器可用 | False - 电机驱动器不可用
'''
KEY_HAL_MOTOR_DRIVER_AVAILABLE = "hal.motor_driver.available"

'''
电机驱动器串口路径
:type str
:values 串口设备路径，如 "/dev/ttyAMA0" 或 "COM3"
'''
KEY_HAL_MOTOR_DRIVER_PORT = "hal.motor_driver.port"

