'''
:brief LLM 客户端
:desc 封装 OpenAI 兼容 API 的调用，支持普通对话与流式输出

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import json
import logging
from typing import AsyncGenerator, Optional

import httpx

logger = logging.getLogger(__name__)


class LlmClient:
    '''OpenAI 兼容 LLM 客户端'''

    def __init__(self, base_url: str, model: str, api_key: str):
        '''
        :brief 初始化 LLM 客户端
        :param base_url: API 基础地址（如 https://api.openai.com/v1）
        :param model: 模型名称
        :param api_key: API 密钥
        '''
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self._timeout = httpx.Timeout(60.0, connect=10.0)

    def _build_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _build_messages(
        self, messages: list[dict], system_prompt: Optional[str] = None
    ) -> list[dict]:
        '''
        :brief 构建完整消息列表，可选插入 system prompt
        '''
        result = []
        if system_prompt:
            result.append({"role": "system", "content": system_prompt})
        result.extend(messages)
        return result

    async def chat(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
        tools: Optional[list] = None,
    ) -> dict:
        '''
        :brief 调用 LLM 对话接口
        :param messages: 消息历史
        :param system_prompt: 系统提示词
        :param tools: 工具/函数定义列表（OpenAI tools 格式）
        :return: 完整的 choice message 字典，包含 content 和可能的 tool_calls
        '''
        full_messages = self._build_messages(messages, system_prompt)
        payload: dict = {
            "model": self.model,
            "messages": full_messages,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_call"] = "auto"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=self._build_headers(),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
                choice = data["choices"][0]["message"]
                return choice
            except httpx.HTTPStatusError as e:
                logger.error("[LLM] HTTP 错误: %s - %s", e.response.status_code, e.response.text)
                raise
            except Exception as e:
                logger.error("[LLM] 请求失败: %s", e)
                raise

    async def stream_chat(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        '''
        :brief SSE 流式对话
        :param messages: 消息历史
        :param system_prompt: 系统提示词
        :return: 逐段返回文本内容的异步生成器
        '''
        full_messages = self._build_messages(messages, system_prompt)
        payload = {
            "model": self.model,
            "messages": full_messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._build_headers(),
                json=payload,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    chunk = line[6:]
                    if chunk.strip() == "[DONE]":
                        break
                    try:
                        obj = json.loads(chunk)
                        delta = obj["choices"][0].get("delta", {})
                        content = delta.get("content")
                        if content:
                            yield content
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue
