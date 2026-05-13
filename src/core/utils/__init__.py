"""
:brief 核心工具模块
:desc 存放跨子模块共享的工具类（PIDController、ColorDetector 等）

:author AI Assistant
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本，从 sub/common/ 和 sub/object_tracking/ 迁入共享工具
"""

from .pid_controller import PIDController
from .color_detector import ColorDetector

__all__ = [
    "PIDController",
    "ColorDetector",
]
