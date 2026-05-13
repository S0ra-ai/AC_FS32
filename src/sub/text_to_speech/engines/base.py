"""
:brief TTS 引擎抽象基类
:desc 定义语音合成引擎的统一接口，支持离线/在线策略切换

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，定义 TTSEngine 抽象接口
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generator, Optional
from sub.logger import Logger

logger = Logger.get_logger("TTSEngine")


class TTSEngine(ABC):
    """
    :brief TTS 引擎抽象基类
    :desc 定义语音合成引擎的统一接口，子类实现离线（Piper）或在线（Aliyun）策略
    """

    def __init__(self, config: dict):
        """
        :brief 构造函数
        :param config: 引擎配置字典
        """
        self._config = config
        self._initialized = False

    @abstractmethod
    def initialize(self) -> bool:
        """
        :brief 初始化引擎
        :desc 加载模型、连接服务等
        :return 是否初始化成功
        """
        ...

    @abstractmethod
    def synthesize(self, text: str) -> Optional[bytes]:
        """
        :brief 合成语音
        :desc 将文本转换为 PCM 音频数据（float32 格式）
        :param text: 待合成文本
        :return 音频字节数据，失败返回 None
        """
        ...

    @abstractmethod
    def synthesize_stream(self, text: str) -> Generator[bytes, None, None]:
        """
        :brief 流式合成语音
        :desc 逐块生成音频数据
        :param text: 待合成文本
        :return 音频数据块生成器
        """
        ...

    @abstractmethod
    def shutdown(self) -> None:
        """
        :brief 释放资源
        """
        ...

    @property
    @abstractmethod
    def engine_name(self) -> str:
        """
        :brief 引擎名称
        """
        ...

    @property
    @abstractmethod
    def is_online(self) -> bool:
        """
        :brief 是否为在线引擎
        """
        ...

    @property
    @abstractmethod
    def sample_rate(self) -> int:
        """
        :brief 引擎输出音频采样率
        """
        ...

    @property
    def is_initialized(self) -> bool:
        """
        :brief 是否已初始化
        """
        return self._initialized
