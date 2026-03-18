'''
:brief Ollama 本地 LLM Provider
:desc 通过 HTTP API 调用本地 Ollama 服务，无需 API 密钥，
      适合离线环境或开发调试

:author AI
:date 2025/07/15
:version 1.0.0
:history
    1.0.0 - 2025/07/15
        :brief 初始版本
'''
from __future__ import annotations

import json
import logging
import time
from typing import Dict, List, Optional
from urllib.request import Request, urlopen
from urllib.error import URLError

from .base import LLMProvider

logger = logging.getLogger(__name__)


class OllamaProvider(LLMProvider):
    '''
    :brief Ollama 本地模型 Provider
    :desc 通过 HTTP API 调用本地 Ollama 服务，无额外 Python 依赖
    '''

    def __init__(self, config: dict):
        '''
        :brief 初始化 Ollama Provider
        :param config: 配置字典
        '''
        super().__init__(config)
        self._host: str = config.get("host", "localhost")
        self._port: int = config.get("port", 11434)
        models = config.get("models", {})
        self.default_model: str = models.get("default", "qwen2.5:7b")
        self._timeout: float = config.get("timeout", 60.0)
        self._max_retries: int = config.get("max_retries", 1)
        self._base_url = f"http://{self._host}:{self._port}"

    def initialize(self) -> bool:
        '''
        :brief 验证 Ollama 服务可用
        '''
        try:
            req = Request(f"{self._base_url}/api/tags", method="GET")
            with urlopen(req, timeout=5) as resp:
                if resp.status == 200:
                    logger.info(
                        f"[Ollama] 初始化成功 host={self._host}:{self._port} "
                        f"model={self.default_model}"
                    )
                    return True
        except (URLError, OSError) as e:
            logger.error(f"[Ollama] 无法连接 Ollama 服务 ({self._base_url}): {e}")
        except Exception as e:
            logger.error(f"[Ollama] 初始化失败: {e}")
        return False

    def chat(self, messages: List[Dict], image_b64: Optional[str] = None) -> str:
        '''
        :brief 调用 Ollama chat API
        '''
        messages_copy = [msg.copy() for msg in messages]

        if image_b64:
            if not isinstance(image_b64, str) or not image_b64.strip():
                logger.warning("[Ollama] image_b64 无效，回退到纯文本模式")
            else:
                for msg in reversed(messages_copy):
                    if msg.get("role") == "user":
                        msg["images"] = [image_b64]
                        break

        payload = {
            "model": self.default_model,
            "messages": messages_copy,
            "stream": False,
        }
        data = json.dumps(payload).encode("utf-8")

        for attempt in range(self._max_retries + 1):
            try:
                start_time = time.monotonic()
                req = Request(
                    f"{self._base_url}/api/chat",
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(req, timeout=self._timeout) as resp:
                    if resp.status != 200:
                        raise ValueError(f"Ollama API returned status {resp.status}")

                    raw = resp.read().decode("utf-8")
                    elapsed = time.monotonic() - start_time

                    try:
                        result = json.loads(raw)
                    except json.JSONDecodeError as e:
                        logger.error(f"[Ollama] JSON 解析失败: {e}")
                        return ""

                    content = result.get("message", {}).get("content", "")
                    if content:
                        logger.debug(
                            f"[Ollama] 响应成功 model={self.default_model} "
                            f"耗时={elapsed:.2f}s 长度={len(content)}"
                        )
                        return content

                    logger.warning("[Ollama] 响应为空")
                    return ""

            except URLError as e:
                logger.warning(
                    f"[Ollama] 网络请求失败 (尝试 {attempt + 1}/{self._max_retries + 1}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0 * (attempt + 1))
            except Exception as e:
                logger.warning(
                    f"[Ollama] 请求失败 (尝试 {attempt + 1}/{self._max_retries + 1}): {e}"
                )
                if attempt < self._max_retries:
                    time.sleep(1.0 * (attempt + 1))

        logger.error("[Ollama] 所有重试均失败")
        return ""

    def shutdown(self) -> None:
        logger.info("[Ollama] 已关闭")

    def get_model_info(self) -> Dict[str, str]:
        return {"default": self.default_model}

    def set_model(self, model_type: str, model_name: str) -> None:
        if model_type == "default":
            self.default_model = model_name
            logger.info(f"[Ollama] 切换模型: {model_name}")


__all__ = ["OllamaProvider"]
