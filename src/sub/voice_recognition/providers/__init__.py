"""
:brief ASR 提供者注册表
:desc 导出所有 ASR 提供者类，供 VoiceRecognition 模块按配置动态选择

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from .base import ASRProvider, ASRResult
from .whisper_provider import WhisperASRProvider
from .aliyun_provider import AliyunASRProvider

__all__ = ["ASRProvider", "ASRResult", "WhisperASRProvider", "AliyunASRProvider"]
