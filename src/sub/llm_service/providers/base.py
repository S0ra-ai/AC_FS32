"""
:brief LLM Provider 抽象基类
:desc 定义所有 LLM Provider 必须实现的接口。
      自定义 Provider 只需继承此类并实现 initialize / chat / shutdown 三个方法。

:author AI
:date 2025/07/15
:version 2.0.0
:history
    2.0.0 - 2025/07/15
        :brief 从 llm_agent 迁移至 llm_service，增加能力查询方法
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from sub.logger import Logger

logger = Logger.get_logger("LLMService.Provider")


class LLMProvider(ABC):
    """
    :brief LLM Provider 抽象基类
    :desc 所有 LLM Provider（内置与自定义）必须继承此类
    """

    def __init__(self, config: dict):
        """
        :brief 初始化 Provider
        :param config: Provider 配置字典（来自 llm_service.json 中对应 provider 配置段）
        """
        self._config = config

    @abstractmethod
    def initialize(self) -> bool:
        """
        :brief 初始化 Provider（验证 API 密钥、建立连接等）
        :return: True 表示初始化成功
        """
        pass

    @abstractmethod
    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        """
        :brief 发送聊天请求并返回响应文本
        :param messages: OpenAI 格式的消息列表 [{"role": "system", "content": "..."}]
        :param image_b64: 可选的 base64 编码 JPEG 图像（用于视觉模型）
        :return: 模型返回的原始文本
        """
        pass

    @abstractmethod
    def shutdown(self) -> None:
        """
        :brief 关闭 Provider，释放资源
        """
        pass

    def supports_vision(self) -> bool:
        """
        :brief 是否支持视觉（多模态）输入
        :return: 默认 False，支持视觉的 Provider 应重写返回 True
        """
        return False

    def supports_streaming(self) -> bool:
        """
        :brief 是否支持流式响应
        :return: 默认 False
        """
        return False

    def get_model_info(self) -> Dict[str, str]:
        """
        :brief 获取当前使用的模型信息
        :return: {"default": "模型名", "vision": "视觉模型名"} 等
        """
        return {}

    def set_model(self, model_type: str, model_name: str) -> None:
        """
        :brief 动态切换模型
        :param model_type: 模型类型标识（如 "default", "vision"）
        :param model_name: 模型名称
        """
        pass


__all__ = ["LLMProvider"]
