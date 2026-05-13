"""
:brief 核心模块
:desc
    前置导入所有核心组件和扩展模块。
    内部模块直接导入，缺失即致命错误。

:author k1d
:date 2025/12/27
:version 2.0.0
:history
    2.0.0 - 2026/03/19
        :brief 移除内部模块的 try/except，缺失即致命错误
    1.0.0 - 2025/12/27
        :brief 初始版本
"""

# 核心组件
from .EventBus import EventBus, Event
from .StateStore import StateStore
from .DataBuffer import DataBuffer, DataStatus
from .StreamChannel import StreamChannel
from .pub.states import *
from .pub.event import *

# 内部模块 — 直接导入，缺失即致命错误
from .ModelManager import ModelManager, get_model_manager
from .hal import (
    VideoDeviceManager,
    Camera,
    AudioDeviceManager,
    AudioInput,
    AudioOutput,
)
from .init import initialize_all, register_initializer, discover_initializers
from .init.submod import SubModule
from .init.model import (
    ModelLoader,
    initialize_models,
    register_model,
    discover_and_register_models,
    MODEL_REGISTRY,
)
from .MainController import MainController


__all__ = [
    "EventBus",
    "Event",
    "StateStore",
    "DataBuffer",
    "DataStatus",
    "StreamChannel",
    "ModelManager",
    "get_model_manager",
    "VideoDeviceManager",
    "Camera",
    "AudioDeviceManager",
    "AudioInput",
    "AudioOutput",
    "initialize_all",
    "register_initializer",
    "discover_initializers",
    "SubModule",
    "ModelLoader",
    "initialize_models",
    "register_model",
    "discover_and_register_models",
    "MODEL_REGISTRY",
    "MainController",
]
