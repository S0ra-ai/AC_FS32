'''
:brief 硬件抽象层状态键定义
:desc 定义硬件设备的可用性状态和设备ID

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 添加 LiDAR 状态键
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

'''
看门狗喂狗线程是否激活
:type bool
:values True - 喂狗线程运行中 | False - 未启用或已停止
'''
KEY_HAL_MOTOR_WATCHDOG_ACTIVE = "hal.motor_driver.watchdog_active"

'''
最近一次成功喂狗的时间戳
:type float
:values Unix 时间戳(秒)，浮点; 0 表示尚未喂过
'''
KEY_HAL_MOTOR_WATCHDOG_LAST_FEED_TS = "hal.motor_driver.watchdog_last_feed_ts"

'''
连续喂狗失败次数 (成功一次清零)
:type int
:values >=0; 达到阈值时发布 SubsystemErrorEvent
'''
KEY_HAL_MOTOR_WATCHDOG_FAIL_COUNT = "hal.motor_driver.watchdog_fail_count"

'''
LiDAR 可用性状态
:type bool
:values True - LiDAR 可用 | False - LiDAR 不可用
'''
KEY_HAL_LIDAR_AVAILABLE = "hal.lidar.available"

'''
LiDAR 设备串口路径
:type str
:values 串口设备路径，如 "/dev/ttyUSB0" 或 "COM3"
'''
KEY_HAL_LIDAR_DEVICE_PORT = "hal.lidar.device_port"

'''
LiDAR 设备型号
:type str
:values LiDAR 型号标识，如 "MS200", "LD19"
'''
KEY_HAL_LIDAR_TYPE = "hal.lidar.type"

