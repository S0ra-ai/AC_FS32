'''状态键定义（已迁移）

此文件已迁移到 core.pub.states
保留此文件仅为向后兼容
'''
from core.pub.states import *

__all__ = ['pub']


# ============================================================================
# 模型管理器状态键
# ============================================================================

KEY_MODEL_MANAGER_INITIALIZED = "model_manager.initialized"
'''
:type bool
:desc 模型管理器是否已初始化
:values True | False
'''

KEY_MODEL_MANAGER_AVAILABLE = "model_manager.available"
'''
:type bool
:desc 模型管理器是否可用
:values True | False
'''

KEY_MODEL_MANAGER_MODELS_COUNT = "model_manager.models_count"
'''
:type int
:desc 已注册的模型数量
:values >= 0
'''

# ============================================================================
# 主控状态键
# ============================================================================

KEY_SYSTEM_INITIALIZED = "system.initialized"
'''
:type bool
:desc 系统是否已完成初始化
:values True | False
'''

KEY_SYSTEM_RUNNING = "system.running"
'''
:type bool
:desc 系统主循环是否正在运行
:values True | False
'''

KEY_SYSTEM_VIDEO_ENABLED = "system.video_enabled"
'''
:type bool
:desc 视频流是否已启用
:values True | False
'''

KEY_SYSTEM_AUDIO_IN_ENABLED = "system.audio_in_enabled"
'''
:type bool
:desc 音频输入流是否已启用
:values True | False
'''

KEY_SYSTEM_AUDIO_OUT_ENABLED = "system.audio_out_enabled"
'''
:type bool
:desc 音频输出流是否已启用
:values True | False
'''

# ============================================================================
# 硬件抽象层状态键
# ============================================================================

KEY_HAL_CAMERA_AVAILABLE = "hal.camera.available"
'''
:type bool
:desc 摄像头是否可用
:values True | False
'''

KEY_HAL_CAMERA_DEVICE_ID = "hal.camera.device_id"
'''
:type int
:desc 当前使用的摄像头设备ID
:values >= 0
'''

KEY_HAL_MICROPHONE_AVAILABLE = "hal.microphone.available"
'''
:type bool
:desc 麦克风是否可用
:values True | False
'''

KEY_HAL_MICROPHONE_DEVICE_ID = "hal.microphone.device_id"
'''
:type int
:desc 当前使用的麦克风设备ID
:values >= 0
'''

KEY_HAL_SPEAKER_AVAILABLE = "hal.speaker.available"
'''
:type bool
:desc 扬声器是否可用
:values True | False
'''

KEY_HAL_SPEAKER_DEVICE_ID = "hal.speaker.device_id"
'''
:type int
:desc 当前使用的扬声器设备ID
:values >= 0
'''

# ============================================================================
# 事件总线状态键
# ============================================================================

KEY_EVENTBUS_SUBSCRIBERS_COUNT = "eventbus.subscribers_count"
'''
:type int
:desc 事件总线订阅者总数
:values >= 0
'''

KEY_EVENTBUS_EVENTS_PUBLISHED = "eventbus.events_published"
'''
:type int
:desc 已发布的事件总数
:values >= 0
'''

# ============================================================================
# 数据缓冲区状态键
# ============================================================================

KEY_DATABUFFER_ITEMS_COUNT = "databuffer.items_count"
'''
:type int
:desc 数据缓冲区中的数据项数量
:values >= 0
'''

KEY_DATABUFFER_MEMORY_USAGE = "databuffer.memory_usage"
'''
:type int
:desc 数据缓冲区内存使用量（字节）
:values >= 0
'''

# ============================================================================
# 状态值枚举定义
# ============================================================================

# 布尔状态值
STATE_TRUE = True
STATE_FALSE = False

# 状态值类型定义（用于类型提示）
BoolState = Literal[True, False]
IntState = int
StrState = str
FloatState = float


# ============================================================================
# 辅助函数
# ============================================================================

def validate_state_key(key: str) -> bool:
    '''
    :brief 验证状态键格式是否符合规范
    :param key: 状态键
    :return: 是否有效
    '''
    if not isinstance(key, str):
        return False
    
    # 状态键应该是点分格式，至少包含两个部分
    parts = key.split('.')
    return len(parts) >= 2 and all(part.isidentifier() for part in parts)


def get_state_key_info(key: str) -> dict:
    '''
    :brief 获取状态键的信息
    :param key: 状态键
    :return: 包含模块和功能的字典
    '''
    parts = key.split('.')
    return {
        'key': key,
        'module': parts[0] if len(parts) > 0 else '',
        'feature': parts[1] if len(parts) > 1 else '',
        'property': '.'.join(parts[2:]) if len(parts) > 2 else '',
    }


__all__ = [
    # 模型管理器
    'KEY_MODEL_MANAGER_INITIALIZED',
    'KEY_MODEL_MANAGER_AVAILABLE',
    'KEY_MODEL_MANAGER_MODELS_COUNT',
    
    # 主控状态
    'KEY_SYSTEM_INITIALIZED',
    'KEY_SYSTEM_RUNNING',
    'KEY_SYSTEM_VIDEO_ENABLED',
    'KEY_SYSTEM_AUDIO_IN_ENABLED',
    'KEY_SYSTEM_AUDIO_OUT_ENABLED',
    
    # 硬件抽象层
    'KEY_HAL_CAMERA_AVAILABLE',
    'KEY_HAL_CAMERA_DEVICE_ID',
    'KEY_HAL_MICROPHONE_AVAILABLE',
    'KEY_HAL_MICROPHONE_DEVICE_ID',
    'KEY_HAL_SPEAKER_AVAILABLE',
    'KEY_HAL_SPEAKER_DEVICE_ID',
    
    # 事件总线
    'KEY_EVENTBUS_SUBSCRIBERS_COUNT',
    'KEY_EVENTBUS_EVENTS_PUBLISHED',
    
    # 数据缓冲区
    'KEY_DATABUFFER_ITEMS_COUNT',
    'KEY_DATABUFFER_MEMORY_USAGE',
    
    # 状态值
    'STATE_TRUE',
    'STATE_FALSE',
    
    # 类型
    'BoolState',
    'IntState',
    'StrState',
    'FloatState',
    
    # 辅助函数
    'validate_state_key',
    'get_state_key_info',
]
