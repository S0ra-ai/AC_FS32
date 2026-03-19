'''
:brief ASR 提供者抽象基类
:desc 定义语音识别提供者的统一接口，支持离线/在线策略切换

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本，定义 ASRProvider 抽象接口和 ASRResult 数据类
'''
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from sub.logger import Logger

logger = Logger.get_logger("ASRProvider")


@dataclass
class ASRResult:
    '''
    :brief 语音识别结果
    :desc 封装 ASR 识别输出，包含文本、置信度、语言等信息
    '''
    text: str = ""
    confidence: float = 0.0
    language: str = ""
    is_final: bool = True


class ASRProvider(ABC):
    '''
    :brief ASR 提供者抽象基类
    :desc 定义语音识别提供者的统一接口，子类实现离线（Whisper）或在线（Aliyun）策略
    '''

    def __init__(self, config: dict):
        '''
        :brief 构造函数
        :param config: 提供者配置字典
        '''
        self._config = config
        self._initialized = False

    @abstractmethod
    def initialize(self) -> bool:
        '''
        :brief 初始化提供者
        :desc 加载模型、连接 API 等
        :return 是否初始化成功
        '''
        ...

    @abstractmethod
    def recognize(self, audio_data: bytes, sample_rate: int = 16000) -> Optional[ASRResult]:
        '''
        :brief 识别音频数据中的语音
        :param audio_data: PCM 音频数据（float32 或 int16）
        :param sample_rate: 采样率
        :return 识别结果，无结果时返回 None
        '''
        ...

    @abstractmethod
    def start_stream(self) -> bool:
        '''
        :brief 启动流式识别模式
        :return 是否成功启动
        '''
        ...

    @abstractmethod
    def feed_audio(self, chunk: bytes) -> Optional[ASRResult]:
        '''
        :brief 流式模式下送入音频块
        :param chunk: 音频数据块
        :return 中间识别结果，无结果时返回 None
        '''
        ...

    @abstractmethod
    def stop_stream(self) -> Optional[ASRResult]:
        '''
        :brief 停止流式识别并获取最终结果
        :return 最终识别结果，无结果时返回 None
        '''
        ...

    @abstractmethod
    def shutdown(self) -> None:
        '''
        :brief 释放资源
        :desc 卸载模型、断开连接等
        '''
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        '''
        :brief 提供者名称
        :return 提供者名称字符串
        '''
        ...

    @property
    @abstractmethod
    def is_online(self) -> bool:
        '''
        :brief 是否为在线提供者
        :return True 表示在线，False 表示离线
        '''
        ...

    @property
    def is_initialized(self) -> bool:
        '''
        :brief 是否已初始化
        '''
        return self._initialized
