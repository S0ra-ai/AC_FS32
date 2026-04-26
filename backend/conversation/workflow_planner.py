'''
:brief 工作流规划器
:desc 利用 LLM 函数调用能力，将用户自然语言指令解析为结构化机器人动作

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import json
import logging
from typing import Optional

from backend.shared_action_registry import from_tool_name, planner_tools

from .llm_client import LlmClient
from .schemas import CommandAction

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是 AC_FS32 机器人控制助手。你的职责是理解用户意图，与用户自然对话，并在需要时控制机器人执行动作。

## 平台类型
- type 1: 小车（Ackermann 底盘，四轮差速）
- type 2: 小狗（四足机器人）

## 行为准则
1. 当用户进行日常对话（闲聊、提问）时，直接用自然语言回复，不调用任何工具。
2. 当用户发出控制指令（如"前进""停下""开灯"）时，调用对应的工具函数，并用简短的自然语言确认。
3. 若指令参数不明确，先询问用户，不要猜测危险参数（如高速运动）。
4. 始终使用中文回复。

## 可用动作
动作工具由共享 Action Registry 生成。你只能调用工具列表中出现的动作，不能发明新动作。
"""

AVAILABLE_ACTIONS: list[dict] = planner_tools()


class WorkflowPlanner:
    '''基于 LLM 的工作流规划器'''

    def __init__(self, llm_client: LlmClient):
        '''
        :brief 初始化规划器
        :param llm_client: LLM 客户端实例
        '''
        self.llm_client = llm_client
        self._tools_schema = self._build_tools_schema()

    @staticmethod
    def _build_tools_schema() -> list[dict]:
        '''
        :brief 将 AVAILABLE_ACTIONS 转换为 OpenAI tools 格式
        :return: OpenAI function calling 工具定义列表
        '''
        return planner_tools()

    async def plan(
        self,
        user_message: str,
        context: Optional[list[dict]] = None,
    ) -> tuple[str, list[CommandAction]]:
        '''
        :brief 解析用户意图并生成动作列表
        :param user_message: 用户消息
        :param context: 对话上下文（消息历史）
        :return: (LLM 回复文本, 动作列表)
        '''
        messages = list(context) if context else []
        messages.append({"role": "user", "content": user_message})

        choice = await self.llm_client.chat(
            messages=messages,
            system_prompt=SYSTEM_PROMPT,
            tools=self._tools_schema,
        )

        reply_text = choice.get("content") or ""
        actions: list[CommandAction] = []

        tool_calls = choice.get("tool_calls")
        if tool_calls:
            for tc in tool_calls:
                func = tc.get("function", {})
                func_name = from_tool_name(func.get("name", ""))
                try:
                    func_args = json.loads(func.get("arguments", "{}"))
                except json.JSONDecodeError:
                    func_args = {}

                actions.append(CommandAction(
                    device_id="",  # 由 engine 填充
                    action=func_name,
                    params=func_args,
                    status="pending",
                ))

            if not reply_text:
                action_names = ", ".join(a.action for a in actions)
                reply_text = f"好的，正在执行：{action_names}"

        return reply_text, actions
