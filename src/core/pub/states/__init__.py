'''
:brief 公共状态键定义
:desc
    状态键命名规范：module.feature.property
    此包包含系统所有公共状态键定义，按模块分类。

:author k1d
:date 2026/01/04
:version 1.1.0
:history
    1.1.0 - 2026/03/18
        :brief 添加视觉、导航状态键
    1.0.0 - 2026/01/04
        :brief 初始版本
'''

from .system import *
from .hal import *
from .model import *
from .infrastructure import *
from .vision import *
from .navigation import *
from .workflow import *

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
    'KEY_HAL_LIDAR_AVAILABLE',
    'KEY_HAL_LIDAR_DEVICE_PORT',
    'KEY_HAL_LIDAR_TYPE',
    
    # Model Manager states
    'KEY_MODEL_MANAGER_INITIALIZED',
    'KEY_MODEL_MANAGER_AVAILABLE',
    'KEY_MODEL_MANAGER_MODELS_COUNT',
    
    # Infrastructure states
    'KEY_EVENTBUS_SUBSCRIBERS_COUNT',
    'KEY_EVENTBUS_EVENTS_PUBLISHED',
    'KEY_DATABUFFER_ITEMS_COUNT',
    'KEY_DATABUFFER_MEMORY_USAGE',
    
    # Vision states
    'KEY_VISION_TRACKING_ACTIVE',
    'KEY_VISION_TRACKING_TARGET_TYPE',
    'KEY_VISION_TRACKING_TARGET_VALUE',
    'KEY_VISION_YOLO_ACTIVE',
    'KEY_VISION_YOLO_MODEL_LOADED',
    'KEY_VISION_GESTURE_ACTIVE',
    'KEY_VISION_LINE_FOLLOWING_ACTIVE',
    
    # Navigation states
    'KEY_NAV_LIDAR_SCANNING',
    'KEY_NAV_LIDAR_MODE',
    'KEY_NAV_OBSTACLE_DETECTED',
    'KEY_NAV_OBSTACLE_DISTANCE',
    'KEY_NAV_SLAM_ACTIVE',
    'KEY_NAV_SLAM_MAP_READY',
    'KEY_NAV_STATUS',
    'KEY_NAV_GOAL_X',
    'KEY_NAV_GOAL_Y',
    'KEY_NAV_GOAL_YAW',
    
    # Workflow states
    'KEY_WORKFLOW_INITIALIZED',
    'KEY_WORKFLOW_RUNNING',
    'KEY_WORKFLOW_CURRENT_ID',
    'KEY_WORKFLOW_CURRENT_NAME',
    'KEY_WORKFLOW_CURRENT_STEP',
    'KEY_WORKFLOW_STEPS_COMPLETED',
    'KEY_WORKFLOW_STEPS_TOTAL',
    'KEY_WORKFLOW_STATUS',
    'KEY_WORKFLOW_REGISTERED_COUNT',
    'KEY_WORKFLOW_EXECUTION_COUNT',
]


