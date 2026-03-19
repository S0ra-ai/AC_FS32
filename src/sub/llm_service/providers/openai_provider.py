'''
:brief OpenAI 兼容 LLM Provider
:desc 支持任何 OpenAI API 兼容服务（OpenAI、Azure OpenAI、DeepSeek、
      Moonshot、智谱等），通过配置 base_url 切换服务商

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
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
    logger.debug("[Deps] openai 库不可用，OpenAI 兼容 LLM 功能将禁用")


class OpenAIProvider(LLMProvider):
    '''
    :brief OpenAI 兼容 API Provider
    :desc 通过配置 base_url 支持 OpenAI、DeepSeek、Moonshot 等兼容服务
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化 OpenAI 兼容 Provider
        :param config: 配置字典
        '''
        super().__init__(config)
        self.api_key: str = config.get("api_key", "")
        self.base_url: str = config.get("base_url", "https://api.openai.com/v1")
        models = config.get("models", {})
        self.default_model: str = models.get("default", "gpt-4o")
        self.vision_model: str = models.get("vision", "gpt-4o")
        self._client: Optional["OpenAI"] = None
        self._max_retries: int = config.get("max_retries", 2)
        self._timeout: float = config.get("timeout", 30.0)

    def initialize(self) -> bool:
        if not _HAS_OPENAI:
            logger.error("[OpenAI] openai 库未安装")
            return False

        if not self.api_key:
            logger.warning("[OpenAI] API 密钥为空")
            return False

        try:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self._timeout,
                max_retries=0,
            )
            logger.info(
                f"[OpenAI] 初始化成功 base_url={self.base_url} "
                f"default={self.default_model}"
            )
            return True
        except Exception as e:
            logger.error(f"[OpenAI] 初始化失败: {e}")
            return False

    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        if self._client is None:
            logger.error("[OpenAI] 客户端未初始化")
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
                    logger.warning("[OpenAI] 响应结构异常：无 choices")
                    return ""
                choice = response.choices[0]
                if not getattr(choice, 'message', None):
                    logger.warning("[OpenAI] 响应结构异常：无 message")
                    return ""
                content = choice.message.content or ""
                if not content:
                    logger.warning("[OpenAI] 响应为空")
                    return ""
                logger.debug(
                    f"[OpenAI] 响应成功 model={model} "
                    f"耗时={elapsed:.2f}s 长度={len(content)}"
                )
                return content

            except Exception as e:
                logger.warning(
                    f"[OpenAI] 请求失败 (尝试 {attempt + 1}/{self._max_retries + 1}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0 * (attempt + 1))

        logger.error("[OpenAI] 所有重试均失败")
        return ""

    def shutdown(self) -> None:
        self._client = None
        logger.info("[OpenAI] 已关闭")

    def supports_vision(self) -> bool:
        return bool(self.vision_model)

    def get_model_info(self) -> Dict[str, str]:
        return {
            "default": self.default_model,
            "vision": self.vision_model,
        }

    def set_model(self, model_type: str, model_name: str) -> None:
        if model_type == "default":
            self.default_model = model_name
            logger.info(f"[OpenAI] 切换默认模型: {model_name}")
        elif model_type == "vision":
            self.vision_model = model_name
            logger.info(f"[OpenAI] 切换视觉模型: {model_name}")

    def _build_messages(
        self, messages: List[Dict], image_b64: Optional[str] = None
    ) -> List[Dict]:
        '''
        :brief 构建多模态消息
        '''
        if not image_b64 or not isinstance(image_b64, str) or not image_b64.strip():
            if image_b64 is not None:
                logger.warning("[OpenAI] image_b64 无效，回退到纯文本模式")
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


__all__ = ["OpenAIProvider"]
