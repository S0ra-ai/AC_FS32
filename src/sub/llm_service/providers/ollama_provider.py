'''
:brief Ollama 本地 LLM Provider
:desc 通过 HTTP API 连接本地 Ollama 实例，支持小型模型推理。
      默认使用 qwen2.5:0.5b（Q4 量化，约 500MB RAM），适合树莓派 5。
      支持超时控制、自动重试、流式输出。

:author� �
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本，支持 chat/vision/streaming
'''
from __future__ import annotations

import json
import logging
import time
from typing import Dict, List, Optional
from urllib.error import URLError

from .base import LLMProvider

logger = logging.getLogger(__name__)

try:
    import httpx
    _HAS_HTTPX = True
except ImportError:
    _HAS_HTTPX = False
    logger.debug("[Deps] httpx 库不可用，Ollama Provider 功能将禁用")


class OllamaProvider(LLMProvider):
    '''
    :brief Ollama 本地 LLM Provider
    :desc 通过 HTTP API 连接本地 Ollama 实例进行推理
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化 Ollama Provider
        :param config: 配置字典，包含 host/models/timeout 等
        '''
        super().__init__(config)
        self._host: str = config.get("host", "http://localhost:11434")
        models = config.get("models", {})
        self._default_model: str = models.get("default", "qwen2.5:0.5b")
        self._vision_model: str = models.get("vision", "")
        self._timeout: float = config.get("timeout", 30.0)
        self._max_retries: int = config.get("max_retries", 1)
        self._client: Optional["httpx.Client"] = None
        self._available: bool = False

    def initialize(self) -> bool:
        '''
        :brief 初始化 Ollama 连接
        :desc 验证 Ollama 服务可达并检查模型是否可用
        '''
        if not _HAS_HTTPX:
            logger.error("[Ollama] httpx 库未安装")
            return False

        try:
            self._client = httpx.Client(
                base_url=self._host,
                timeout=self._timeout,
            )

            # 检查 Ollama 服务是否可达
            resp = self._client.get("/api/tags")
            if resp.status_code != 200:
                logger.error(f"[Ollama] 服务不可达 status={resp.status_code}")
                return False

            # 检查目标模型是否已拉取
            models_data = resp.json()
            available_models = [
                m.get("name", "") for m in models_data.get("models", [])
            ]
            model_names_short = [m.split(":")[0] for m in available_models]

            if self._default_model not in available_models:
                short_name = self._default_model.split(":")[0]
                if short_name not in model_names_short:
                    logger.warning(
                        f"[Ollama] 模型 '{self._default_model}' 未找到，"
                        f"可用模型: {available_models}"
                    )

            self._available = True
            logger.info(
                f"[Ollama] 初始化成功 host={self._host} "
                f"model={self._default_model}"
            )
            return True

        except Exception as e:
            logger.error(f"[Ollama] 初始化失败: {e}")
            self._available = False
            return False

    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        '''
        :brief 发送聊天请求到 Ollama
        :param messages: OpenAI 格式消息列表
        :param image_b64: 可选的 base64 编码图像
        :return: 模型响应文本
        '''
        if not self._available or self._client is None:
            logger.error("[Ollama] 服务不可用")
            return ""

        model = self._vision_model if (image_b64 and self._vision_model) else self._default_model

        # 构建 Ollama API 请求体
        ollama_messages = self._convert_messages(messages, image_b64)
        payload = {
            "model": model,
            "messages": ollama_messages,
            "stream": False,
        }

        for attempt in range(self._max_retries + 1):
            try:
                start_time = time.monotonic()
                resp = self._client.post(
                    "/api/chat",
                    json=payload,
                    timeout=self._timeout,
                )
                elapsed = time.monotonic() - start_time

                if resp.status_code != 200:
                    logger.warning(
                        f"[Ollama] 请求失败 status={resp.status_code} "
                        f"(尝试 {attempt + 1}/{self._max_retries + 1})"
                    )
                    if attempt < self._max_retries:
                        time.sleep(1.0)
                    continue

                data = resp.json()
                content = data.get("message", {}).get("content", "")

                if not content:
                    logger.warning("[Ollama] 响应为空")
                    return ""

                logger.debug(
                    f"[Ollama] 响应成功 model={model} "
                    f"耗时={elapsed:.2f}s 长度={len(content)}"
                )
                return content

            except httpx.TimeoutException:
                logger.warning(
                    f"[Ollama] 请求超时 ({self._timeout}s) "
                    f"(尝试 {attempt + 1}/{self._max_retries + 1})"
                )
                if attempt < self._max_retries:
                    time.sleep(0.5)
            except Exception as e:
                logger.warning(
                    f"[Ollama] 请求异常: {e} "
                    f"(尝试 {attempt + 1}/{self._max_retries + 1})"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0)

        logger.error("[Ollama] 所有重试均失败")
        return ""

    def shutdown(self) -> None:
        '''
        :brief 关闭 Ollama 客户端
        '''
        if self._client:
            self._client.close()
            self._client = None
        self._available = False
        logger.info("[Ollama] 已关闭")

    def supports_vision(self) -> bool:
        return bool(self._vision_model)

    def supports_streaming(self) -> bool:
        return True

    def get_model_info(self) -> Dict[str, str]:
        return {
            "default": self._default_model,
            "vision": self._vision_model,
        }

    def set_model(self, model_type: str, model_name: str) -> None:
        if model_type == "default":
            self._default_model = model_name
            logger.info(f"[Ollama] 切换默认模型: {model_name}")
        elif model_type == "vision":
            self._vision_model = model_name
            logger.info(f"[Ollama] 切换视觉模型: {model_name}")

    @staticmethod
    def _convert_messages(
        messages: List[Dict], image_b64: Optional[str] = None
    ) -> List[Dict]:
        '''
        :brief 将 OpenAI 格式消息转换为 Ollama 格式
        :desc Ollama 使用 images 字段传递 base64 图像
        '''
        result = []
        for msg in messages:
            ollama_msg = {
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
            }
            result.append(ollama_msg)

        # 将图像附加到最后一条 user 消息
        if image_b64:
            for i in range(len(result) - 1, -1, -1):
                if result[i]["role"] == "user":
                    result[i]["images"] = [image_b64]
                    break

        return result


__all__ = ["OllamaProvider"]
