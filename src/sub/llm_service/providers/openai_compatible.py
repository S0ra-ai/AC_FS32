'''
:brief 统一 OpenAI 兼容 LLM Provider
:desc 基于 openai 库的统一 Provider，兼容所有 OpenAI 协议的服务端点：
      - 阿里云 DashScope（qwen 系列）
      - OpenAI 官方（gpt 系列）
      - Ollama 本地推理（任意 GGUF 模型）
      - DeepSeek / Moonshot / 智谱等第三方服务
      通过 base_url + api_key + model 三要素即可对接任意后端。
      向后兼容旧配置格式（models.default / models.vision / host）。

:author Copilot
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本，统一替代 AliyunLLMProvider / OpenAIProvider / OllamaProvider
'''
from __future__ import annotations

import time
from typing import Dict, List, Optional

from .base import LLMProvider
from sub.logger import Logger

logger = Logger.get_logger("LLMService.OpenAI")

try:
    from openai import OpenAI
    _HAS_OPENAI = True
except ImportError:
    _HAS_OPENAI = False
    logger.warning("[LLM] openai 库未安装，LLM 功能不可用")


class OpenAICompatibleProvider(LLMProvider):
    '''
    :brief 统一 OpenAI 兼容 LLM Provider
    :desc 通过 openai 库访问任意 OpenAI 协议兼容服务
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化 Provider
        :param config: 配置字典，支持以下键：
            - base_url: API 端点（默认 http://localhost:11434/v1）
            - api_key: API 密钥（默认 "ollama"）
            - model: 默认模型名（默认 "qwen2.5:0.5b"）
            - vision_model: 视觉模型名（默认 ""）
            - timeout: 请求超时秒数（默认 30.0）
            - max_retries: 最大重试次数（默认 2）
            - 兼容旧格式：models.default / models.vision / host
        '''
        super().__init__(config)

        # base_url：优先 base_url，其次 host + "/v1"
        if "base_url" in config:
            self._base_url: str = config["base_url"]
        elif "host" in config:
            host = config["host"].rstrip("/")
            self._base_url = f"{host}/v1"
        else:
            self._base_url = "http://localhost:11434/v1"

        self._api_key: str = config.get("api_key", "ollama")

        # 模型名：优先顶层 model/vision_model，其次 models.default/models.vision
        models = config.get("models", {})
        self._default_model: str = config.get(
            "model", models.get("default", "qwen2.5:0.5b")
        )
        self._vision_model: str = config.get(
            "vision_model", models.get("vision", "")
        )

        self._timeout: float = config.get("timeout", 30.0)
        self._max_retries: int = config.get("max_retries", 2)
        self._client: Optional["OpenAI"] = None

    def initialize(self) -> bool:
        '''
        :brief 创建 OpenAI 客户端
        :return: True 表示初始化成功
        '''
        if not _HAS_OPENAI:
            logger.error("[LLM] openai 库未安装")
            return False

        # Ollama 等本地服务不验证 key，但 openai 库要求非空
        if not self._api_key:
            self._api_key = "ollama"

        try:
            self._client = OpenAI(
                api_key=self._api_key,
                base_url=self._base_url,
                timeout=self._timeout,
                max_retries=0,  # 由本类自行管理重试
            )
            logger.info(
                f"[LLM] 初始化成功 base_url={self._base_url} "
                f"model={self._default_model} vision={self._vision_model}"
            )
            return True
        except Exception as e:
            logger.error(f"[LLM] 初始化失败: {e}")
            return False

    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        '''
        :brief 发送聊天请求并返回响应文本
        :param messages: OpenAI 格式消息列表
        :param image_b64: 可选的 base64 编码 JPEG 图像
        :return: 模型响应文本，失败返回空字符串
        '''
        if self._client is None:
            logger.error("[LLM] 客户端未初始化")
            return ""

        model = self._vision_model if (image_b64 and self._vision_model) else self._default_model
        request_messages = self._build_messages(messages, image_b64)

        for attempt in range(self._max_retries + 1):
            try:
                start_time = time.monotonic()
                response = self._client.chat.completions.create(
                    model=model,
                    messages=request_messages,
                )
                elapsed = time.monotonic() - start_time

                if response.choices and response.choices[0].message.content:
                    content = response.choices[0].message.content
                    logger.debug(
                        f"[LLM] 响应成功 model={model} "
                        f"耗时={elapsed:.2f}s 长度={len(content)}"
                    )
                    return content

                logger.warning("[LLM] 响应为空")
                return ""

            except Exception as e:
                logger.warning(
                    f"[LLM] 请求失败 (尝试 {attempt + 1}/{self._max_retries + 1}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0 * (attempt + 1))

        logger.error("[LLM] 所有重试均失败")
        return ""

    def shutdown(self) -> None:
        '''
        :brief 关闭 Provider，释放资源
        '''
        self._client = None
        logger.info("[LLM] 已关闭")

    def supports_vision(self) -> bool:
        '''
        :brief 是否支持视觉输入
        :return: vision_model 非空时返回 True
        '''
        return bool(self._vision_model)

    def supports_streaming(self) -> bool:
        '''
        :brief 是否支持流式响应
        :return: True
        '''
        return True

    def get_model_info(self) -> Dict[str, str]:
        '''
        :brief 获取当前模型信息
        :return: 包含 default 和 vision 模型名的字典
        '''
        return {
            "default": self._default_model,
            "vision": self._vision_model,
        }

    def set_model(self, model_type: str, model_name: str) -> None:
        '''
        :brief 动态切换模型
        :param model_type: "default" 或 "vision"
        :param model_name: 模型名称
        '''
        if model_type == "default":
            self._default_model = model_name
            logger.info(f"[LLM] 切换默认模型: {model_name}")
        elif model_type == "vision":
            self._vision_model = model_name
            logger.info(f"[LLM] 切换视觉模型: {model_name}")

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
        if not image_b64:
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


__all__ = ["OpenAICompatibleProvider"]
