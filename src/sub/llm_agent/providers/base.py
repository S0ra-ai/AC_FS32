'''
:brief LLM 提供商抽象基类
:desc 定义所有 LLM 提供商必须实现的接口

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    '''
    :brief LLM 提供商抽象基类
    :desc 所有 LLM 提供商必须继承此类并实现抽象方法
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化提供商
        :param config: 提供商配置字典
        '''
        self._config = config

    @abstractmethod
    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        '''
        :brief 发送聊天请求并返回响应文本
        :param messages: OpenAI 格式的消息列表
        :param image_b64: 可选的 base64 编码图像（用于视觉模型）
        :return: 模型返回的原始文本
        '''
        pass

    @abstractmethod
    def initialize(self) -> bool:
        '''
        :brief 初始化提供商（验证 API 密钥等）
        :return: True 表示初始化成功
        '''
        pass

    @abstractmethod
    def shutdown(self) -> None:
        '''
        :brief 关闭提供商，释放资源
        '''
        pass


__all__ = ["LLMProvider"]
