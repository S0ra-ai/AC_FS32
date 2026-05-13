"""
:brief TTS 引擎注册表
:desc 导出所有 TTS 引擎类，供 TextToSpeechController 按配置动态选择

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from .base import TTSEngine
from .piper_engine import PiperTTSEngine
from .aliyun_engine import AliyunTTSEngine

__all__ = ["TTSEngine", "PiperTTSEngine", "AliyunTTSEngine"]
