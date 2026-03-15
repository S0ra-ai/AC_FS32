'''
:brief 核心模块
:desc
    前置导入所有核心组件和扩展模块。
    通过状态标记来表示可选模块是否可用。

:author k1d
:date 2025/12/27
:version 1.0.0
:history
    1.0.0 - 2025/12/27
        :brief 初始版本
'''
import logging

logger = logging.getLogger(__name__)

# 核心组件
from .EventBus import EventBus, Event
from .StateStore import StateStore
from .DataBuffer import DataBuffer, DataStatus
from .StreamChannel import StreamChannel
from .pub.states import *
from .pub.event import *

# 模型管理器
_MODEL_MANAGER_AVAILABLE = False
try:
    from .ModelManager import ModelManager, get_model_manager
    _MODEL_MANAGER_AVAILABLE = True
except ImportError as e:
    logger.warning(f"ModelManager not available: {e}")
    ModelManager = None
    get_model_manager = None

# 硬件抽象层
_HAL_AVAILABLE = False
try:
    from .hal import (
        VideoDeviceManager,
        Camera,
        AudioDeviceManager,
        AudioInput,
        AudioOutput,
    )
    _HAL_AVAILABLE = True
except ImportError as e:
    logger.warning(f"HAL not available: {e}")
    VideoDeviceManager = None
    Camera = None
    AudioDeviceManager = None
    AudioInput = None
    AudioOutput = None

# 初始化系统
_INIT_SYSTEM_AVAILABLE = False
try:
    from .init import initialize_all, register_initializer, discover_initializers
    _INIT_SYSTEM_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Init system not available: {e}")
    initialize_all = None
    register_initializer = None
    discover_initializers = None

# 子模块系统
_SUBMODULE_SYSTEM_AVAILABLE = False
try:
    from .init.submod import SubModule
    _SUBMODULE_SYSTEM_AVAILABLE = True
except ImportError as e:
    logger.warning(f"SubModule system not available: {e}")
    SubModule = None

# 模型系统
_MODEL_SYSTEM_AVAILABLE = False
try:
    from .init.model import (
        ModelLoader,
        initialize_models,
        register_model,
        discover_and_register_models,
        MODEL_REGISTRY,
    )
    _MODEL_SYSTEM_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Model system not available: {e}")
    ModelLoader = None
    initialize_models = None
    register_model = None
    discover_and_register_models = None
    MODEL_REGISTRY = None

# 主控制器
try:
    from .MainController import MainController
except ImportError as e:
    logger.warning(f"MainController not available: {e}")
    MainController = None


def is_model_manager_available() -> bool:
    return _MODEL_MANAGER_AVAILABLE


def is_hal_available() -> bool:
    return _HAL_AVAILABLE


def is_init_system_available() -> bool:
    return _INIT_SYSTEM_AVAILABLE


def is_submodule_system_available() -> bool:
    return _SUBMODULE_SYSTEM_AVAILABLE


def is_model_system_available() -> bool:
    return _MODEL_SYSTEM_AVAILABLE


def get_core_status() -> dict:
    '''获取核心模块的可用性状态'''
    return {
        'model_manager': _MODEL_MANAGER_AVAILABLE,
        'hal': _HAL_AVAILABLE,
        'init_system': _INIT_SYSTEM_AVAILABLE,
        'submodule_system': _SUBMODULE_SYSTEM_AVAILABLE,
        'model_system': _MODEL_SYSTEM_AVAILABLE,
    }


__all__ = [
    'EventBus',
    'Event',
    'StateStore',
    'DataBuffer',
    'DataStatus',
    'StreamChannel',
    'ModelManager',
    'get_model_manager',
    'VideoDeviceManager',
    'Camera',
    'AudioDeviceManager',
    'AudioInput',
    'AudioOutput',
    'initialize_all',
    'register_initializer',
    'discover_initializers',
    'SubModule',
    'ModelLoader',
    'initialize_models',
    'register_model',
    'discover_and_register_models',
    'MODEL_REGISTRY',
    'MainController',
    'is_model_manager_available',
    'is_hal_available',
    'is_init_system_available',
    'is_submodule_system_available',
    'is_model_system_available',
    'get_core_status',
]
