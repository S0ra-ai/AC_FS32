'''系统公共状态键定义

状态键命名规范：module.feature.property
'''
from typing import Literal


# 模型管理器
# type: bool - 模型管理器是否已初始化
KEY_MODEL_MANAGER_INITIALIZED = "model_manager.initialized"

# type: bool - 模型管理器是否可用
KEY_MODEL_MANAGER_AVAILABLE = "model_manager.available"

# type: int - 已注册的模型数量
KEY_MODEL_MANAGER_MODELS_COUNT = "model_manager.models_count"


# 系统状态
# type: bool - 系统是否已完成初始化
KEY_SYSTEM_INITIALIZED = "system.initialized"

# type: bool - 系统主循环是否正在运行
KEY_SYSTEM_RUNNING = "system.running"

# type: bool - 视频流是否已启用
KEY_SYSTEM_VIDEO_ENABLED = "system.video_enabled"

# type: bool - 音频输入流是否已启用
KEY_SYSTEM_AUDIO_IN_ENABLED = "system.audio_in_enabled"

# type: bool - 音频输出流是否已启用
KEY_SYSTEM_AUDIO_OUT_ENABLED = "system.audio_out_enabled"


# 硬件抽象层
# type: bool - 摄像头是否可用
KEY_HAL_CAMERA_AVAILABLE = "hal.camera.available"

# type: int - 当前使用的摄像头设备ID
KEY_HAL_CAMERA_DEVICE_ID = "hal.camera.device_id"

# type: bool - 麦克风是否可用
KEY_HAL_MICROPHONE_AVAILABLE = "hal.microphone.available"

# type: int - 当前使用的麦克风设备ID
KEY_HAL_MICROPHONE_DEVICE_ID = "hal.microphone.device_id"

# type: bool - 扬声器是否可用
KEY_HAL_SPEAKER_AVAILABLE = "hal.speaker.available"

# type: int - 当前使用的扬声器设备ID
KEY_HAL_SPEAKER_DEVICE_ID = "hal.speaker.device_id"


# 事件总线
# type: int - 事件总线订阅者总数
KEY_EVENTBUS_SUBSCRIBERS_COUNT = "eventbus.subscribers_count"

# type: int - 已发布的事件总数
KEY_EVENTBUS_EVENTS_PUBLISHED = "eventbus.events_published"


# 数据缓冲区
# type: int - 数据缓冲区中的数据项数量
KEY_DATABUFFER_ITEMS_COUNT = "databuffer.items_count"

# type: int - 数据缓冲区内存使用量（字节）
KEY_DATABUFFER_MEMORY_USAGE = "databuffer.memory_usage"


# 状态值类型
BoolState = Literal[True, False]
IntState = int
StrState = str
FloatState = float


def validate_state_key(key: str) -> bool:
    '''验证状态键格式'''
    if not isinstance(key, str):
        return False
    parts = key.split('.')
    return len(parts) >= 2 and all(part.isidentifier() for part in parts)


def get_state_key_info(key: str) -> dict:
    '''获取状态键的信息'''
    parts = key.split('.')
    return {
        'key': key,
        'module': parts[0] if len(parts) > 0 else '',
        'feature': parts[1] if len(parts) > 1 else '',
        'property': '.'.join(parts[2:]) if len(parts) > 2 else '',
    }


__all__ = [
    'KEY_MODEL_MANAGER_INITIALIZED',
    'KEY_MODEL_MANAGER_AVAILABLE',
    'KEY_MODEL_MANAGER_MODELS_COUNT',
    'KEY_SYSTEM_INITIALIZED',
    'KEY_SYSTEM_RUNNING',
    'KEY_SYSTEM_VIDEO_ENABLED',
    'KEY_SYSTEM_AUDIO_IN_ENABLED',
    'KEY_SYSTEM_AUDIO_OUT_ENABLED',
    'KEY_HAL_CAMERA_AVAILABLE',
    'KEY_HAL_CAMERA_DEVICE_ID',
    'KEY_HAL_MICROPHONE_AVAILABLE',
    'KEY_HAL_MICROPHONE_DEVICE_ID',
    'KEY_HAL_SPEAKER_AVAILABLE',
    'KEY_HAL_SPEAKER_DEVICE_ID',
    'KEY_EVENTBUS_SUBSCRIBERS_COUNT',
    'KEY_EVENTBUS_EVENTS_PUBLISHED',
    'KEY_DATABUFFER_ITEMS_COUNT',
    'KEY_DATABUFFER_MEMORY_USAGE',
    'BoolState',
    'IntState',
    'StrState',
    'FloatState',
    'validate_state_key',
    'get_state_key_info',
]
