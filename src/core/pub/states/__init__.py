'''
:brief 公共状态键定义
:desc
    状态键命名规范：module.feature.property
    此包包含系统所有公共状态键定义，按模块分类。

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
'''

from .system import *
from .hal import *
from .model import *
from .infrastructure import *

__all__ = [
    # Platform constants
    'PLATFORM_TEST',
    'PLATFORM_CAR',
    'PLATFORM_DOG',
    'PLATFORM_NAMES',
    
    # System states
    'KEY_SYSTEM_PLATFORM',
    'KEY_SYSTEM_INITIALIZED',
    'KEY_SYSTEM_RUNNING',
    'KEY_SYSTEM_VIDEO_ENABLED',
    'KEY_SYSTEM_AUDIO_IN_ENABLED',
    'KEY_SYSTEM_AUDIO_OUT_ENABLED',
    
    # HAL states
    'KEY_HAL_CAMERA_AVAILABLE',
    'KEY_HAL_CAMERA_DEVICE_ID',
    'KEY_HAL_MICROPHONE_AVAILABLE',
    'KEY_HAL_MICROPHONE_DEVICE_ID',
    'KEY_HAL_SPEAKER_AVAILABLE',
    'KEY_HAL_SPEAKER_DEVICE_ID',
    'KEY_HAL_MOTOR_DRIVER_AVAILABLE',
    'KEY_HAL_MOTOR_DRIVER_PORT',
    
    # Model Manager states
    'KEY_MODEL_MANAGER_INITIALIZED',
    'KEY_MODEL_MANAGER_AVAILABLE',
    'KEY_MODEL_MANAGER_MODELS_COUNT',
    
    # Infrastructure states
    'KEY_EVENTBUS_SUBSCRIBERS_COUNT',
    'KEY_EVENTBUS_EVENTS_PUBLISHED',
    'KEY_DATABUFFER_ITEMS_COUNT',
    'KEY_DATABUFFER_MEMORY_USAGE',
]


