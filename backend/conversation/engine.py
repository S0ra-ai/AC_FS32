'''
:brief 对话引擎
:desc 核心编排器，串联上下文管理、LLM 调用、工作流规划和命令执行

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import base64
import logging
from typing import Any, Optional

from .command_builder import ConversationCommandBuilder
from .context_manager import ContextManager
from .llm_client import LlmClient
from .schemas import ChatRequest, ChatResponse, CommandAction
from .workflow_planner import WorkflowPlanner

logger = logging.getLogger(__name__)


class ConversationEngine:
    '''对话引擎：接收用户输入 → LLM 理解 → 动作规划 → 命令执行 → 返回结果'''

    def __init__(
        self,
        llm_client: LlmClient,
        workflow_planner: WorkflowPlanner,
        command_builder: ConversationCommandBuilder,
        context_manager: ContextManager,
    ):
        '''
        :brief 初始化对话引擎
        :param llm_client: LLM 客户端
        :param workflow_planner: 工作流规划器
        :param command_builder: 命令构建器
        :param context_manager: 上下文管理器
        '''
        self.llm_client = llm_client
        self.planner = workflow_planner
        self.cmd_builder = command_builder
        self.ctx = context_manager

    async def chat(
        self,
        request: ChatRequest,
        mqtt_bridge: Any,
        user_id: Optional[str] = None,
    ) -> ChatResponse:
        '''
        :brief 处理一次文本对话
        :param request: 对话请求
        :param mqtt_bridge: MQTT 桥接实例
        :param user_id: 当前用户 ID（用于 DB 持久化）
        :return: 对话响应（含回复文本和执行动作）
        '''
        # 获取或创建会话
        conv_id = request.conversation_id
        if not conv_id or not self.ctx.exists(conv_id):
            conv_id = self.ctx.create_conversation(user_id=user_id)

        # 记录用户消息
        self.ctx.add_message(conv_id, "user", request.message,
                             user_id=user_id, device_id=request.device_id)

        # 获取上下文历史
        history = self.ctx.get_history(conv_id)

        # 调用 LLM 规划
        reply_text, actions = await self.planner.plan(
            user_message=request.message,
            context=history[:-1],  # 排除刚添加的本条消息（plan 内部会追加）
        )

        # 填充 device_id
        if request.device_id and actions:
            actions = [
                a.model_copy(update={"device_id": request.device_id})
                for a in actions
            ]

        # 执行动作
        executed_actions: list[CommandAction] = []
        if actions and mqtt_bridge is not None:
            executed_actions = await self.cmd_builder.execute_actions(
                actions, mqtt_bridge
            )
            self.ctx.add_action_results(conv_id, executed_actions, user_id=user_id)
        elif actions:
            # 无 MQTT 桥接时标记为 pending
            executed_actions = actions
            self.ctx.add_action_results(conv_id, executed_actions, user_id=user_id)
            logger.warning("[Engine] MQTT 桥接不可用，动作未执行")

        # 记录助手回复
        self.ctx.add_message(conv_id, "assistant", reply_text,
                             user_id=user_id, device_id=request.device_id)
        self.ctx.trim(conv_id)

        return ChatResponse(
            reply=reply_text,
            conversation_id=conv_id,
            actions=executed_actions,
        )

    async def voice_chat(
        self,
        audio_data: str,
        audio_format: str,
        device_id: Optional[str],
        mqtt_bridge: Any,
    ) -> ChatResponse:
        '''
        :brief 处理语音对话：STT → 文本对话
        :param audio_data: Base64 编码的音频数据
        :param audio_format: 音频格式（wav / mp3）
        :param device_id: 目标设备 ID
        :param mqtt_bridge: MQTT 桥接实例
        :return: 对话响应
        '''
        transcribed = await self._transcribe(audio_data, audio_format)
        if not transcribed:
            return ChatResponse(
                reply="抱歉，未能识别语音内容，请重试。",
                conversation_id=self.ctx.create_conversation(),
                actions=[],
            )

        request = ChatRequest(message=transcribed, device_id=device_id)
        return await self.chat(request, mqtt_bridge)

    async def _transcribe(self, audio_b64: str, audio_format: str) -> str:
        '''
        :brief 调用 Whisper API 进行语音识别
        :param audio_b64: Base64 编码音频
        :param audio_format: 音频格式
        :return: 识别出的文本
        '''
        import httpx

        audio_bytes = base64.b64decode(audio_b64)
        file_name = f"audio.{audio_format}"

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.llm_client.base_url}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self.llm_client.api_key}"},
                    files={"file": (file_name, audio_bytes, f"audio/{audio_format}")},
                    data={"model": "whisper-1"},
                )
                resp.raise_for_status()
                return resp.json().get("text", "")
        except Exception as e:
            logger.error("[Engine] 语音识别失败: %s", e)
            return ""
