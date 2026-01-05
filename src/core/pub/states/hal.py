'''
:brief 硬件抽象层状态键定义
:desc 定义硬件设备的可用性状态和设备ID，包括摄像头、麦克风、扬声器等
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

