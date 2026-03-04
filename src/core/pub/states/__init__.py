'''
:brief 公共状态键定义
:desc 
    状态键命名规范：module.feature.property
    
    此包包含系统所有公共状态键定义，按模块分类：
    - system: 系统核心状态
    - hal: 硬件抽象层状态
    - model: 模型管理器状态
    - infrastructure: 基础设施状态（EventBus, StateStore, DataBuffer 等）

:usage
    from core.pub.states import (
        KEY_SYSTEM_INITIALIZED,
        KEY_HAL_CAMERA_AVAILABLE,
        KEY_MODEL_MANAGER_AVAILABLE,
    )
    
    # 或按模块导入
    from core.pub.states.system import KEY_SYSTEM_INITIALIZED
    from core.pub.states.hal import KEY_HAL_CAMERA_AVAILABLE

:note
    状态键注释格式示例：
        文档字符串说明状态用途和含义
        :type 数据类型
        :values 可能的值或范围
'''

from .system import *
from .hal import *
from .model import *
from .infrastructure import *

__all__ = [
    # System states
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


