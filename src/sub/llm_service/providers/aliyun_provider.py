'''
:brief 阿里云 DashScope LLM Provider
:desc 基于 OpenAI 兼容接口调用阿里云 DashScope 大模型服务，
      支持纯文本（qwen-max）和视觉多模态（qwen-vl-max）模型

:author AI
:date 2025/07/15
:version 2.0.0
:history
    2.0.0 - 2025/07/15
        :brief 从 llm_agent 迁移至 llm_service
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional

from .base import LLMProvider

logger = logging.getLogger(__name__)

try:
    from openai import OpenAI
    _HAS_OPENAI = True
except ImportError:
    _HAS_OPENAI = False
    logger.warning("[AliyunLLM] openai 库未安装，LLM 功能不可用")


class AliyunLLMProvider(LLMProvider):
    '''
    :brief 阿里云 DashScope LLM Provider
    :desc 使用 OpenAI 兼容 API 访问 DashScope 服务
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化阿里云 Provider
        :param config: 配置字典，包含 api_key, base_url, models 等
        '''
        super().__init__(config)
        self.api_key: str = config.get("api_key", "")
        self.base_url: str = config.get(
            "base_url",
            "https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        models = config.get("models", {})
        self.default_model: str = models.get("default", "qwen-max-latest")
        self.vision_model: str = models.get("vision", "qwen-vl-max-latest")
        self._client: Optional["OpenAI"] = None
        self._max_retries: int = config.get("max_retries", 2)
        self._timeout: float = config.get("timeout", 30.0)

    def initialize(self) -> bool:
        '''
        :brief 初始化 OpenAI 客户端
        :return: True 表示初始化成功
        '''
        if not _HAS_OPENAI:
            logger.error("[AliyunLLM] openai 库未安装")
            return False

        if not self.api_key:
            logger.warning("[AliyunLLM] API 密钥为空，LLM 功能不可用")
            return False

        try:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self._timeout,
                max_retries=0,
            )
            logger.info(
                f"[AliyunLLM] 初始化成功 default={self.default_model} vision={self.vision_model}"
            )
            return True
        except Exception as e:
            logger.error(f"[AliyunLLM] 初始化失败: {e}")
            return False

    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        '''
        :brief 调用 LLM 进行对话
        :param messages: OpenAI 格式消息列表
        :param image_b64: 可选的 base64 编码图像
        :return: 模型响应文本
        '''
        if self._client is None:
            logger.error("[AliyunLLM] 客户端未初始化")
            return ""

        model = self.vision_model if image_b64 else self.default_model
        request_messages = self._build_messages(messages, image_b64)

        for attempt in range(self._max_retries + 1):
            try:
                start_time = time.monotonic()
                response = self._client.chat.completions.create(
                    model=model,
                    messages=request_messages,
                )
                elapsed = time.monotonic() - start_time

                if not response or not getattr(response, 'choices', None):
                    logger.warning("[AliyunLLM] 响应结构异常：无 choices")
                    return ""
                choice = response.choices[0]
                if not getattr(choice, 'message', None):
                    logger.warning("[AliyunLLM] 响应结构异常：无 message")
                    return ""
                content = choice.message.content or ""
                if not content:
                    logger.warning("[AliyunLLM] 响应为空")
                    return ""
                logger.debug(
                    f"[AliyunLLM] 响应成功 model={model} "
                    f"耗时={elapsed:.2f}s 长度={len(content)}"
                )
                return content

            except Exception as e:
                logger.warning(
                    f"[AliyunLLM] 请求失败 (尝试 {attempt + 1}/{self._max_retries + 1}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0 * (attempt + 1))

        logger.error("[AliyunLLM] 所有重试均失败")
        return ""

    def shutdown(self) -> None:
        '''
        :brief 关闭 Provider
        '''
        self._client = None
        logger.info("[AliyunLLM] 已关闭")

    def supports_vision(self) -> bool:
        return bool(self.vision_model)

    def get_model_info(self) -> Dict[str, str]:
        return {
            "default": self.default_model,
            "vision": self.vision_model,
        }

    def set_model(self, model_type: str, model_name: str) -> None:
        '''
        :brief 动态切换模型
        :param model_type: "default" 或 "vision"
        :param model_name: 模型名称
        '''
        if model_type == "default":
            self.default_model = model_name
            logger.info(f"[AliyunLLM] 切换默认模型: {model_name}")
        elif model_type == "vision":
            self.vision_model = model_name
            logger.info(f"[AliyunLLM] 切换视觉模型: {model_name}")

    # ============ 私有方法 ============

    def _build_messages(
        self, messages: List[Dict], image_b64: Optional[str] = None
    ) -> List[Dict]:
        '''
        :brief 构建 API 请求消息体
        :desc 如果有图像，将最后一条用户消息转换为多模态格式
        :param messages: 原始消息列表
        :param image_b64: base64 编码图像
        :return: 处理后的消息列表
        '''
        if not image_b64 or not isinstance(image_b64, str) or not image_b64.strip():
            if image_b64 is not None:
                logger.warning("[AliyunLLM] image_b64 无效，回退到纯文本模式")
            return messages

        result = list(messages)

        for i in range(len(result) - 1, -1, -1):
            if result[i].get("role") == "user":
                text_content = result[i].get("content", "")
                result[i] = {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_b64}",
                            },
                        },
                        {
                            "type": "text",
                            "text": text_content,
                        },
                    ],
                }
                break

        return result


__all__ = ["AliyunLLMProvider"]
