'''
:brief 对话模块
:desc 提供自然语言对话、意图识别、工作流规划和机器人命令执行能力

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from .command_builder import ConversationCommandBuilder
from .context_manager import ContextManager
from .engine import ConversationEngine
from .llm_client import LlmClient
from .router import init_router, router
from .schemas import ChatRequest, ChatResponse, CommandAction, ConversationHistory, VoiceRequest
from .workflow_planner import WorkflowPlanner

__all__ = [
    "LlmClient",
    "WorkflowPlanner",
    "ConversationCommandBuilder",
    "ContextManager",
    "ConversationEngine",
    "ChatRequest",
    "ChatResponse",
    "CommandAction",
    "VoiceRequest",
    "ConversationHistory",
    "router",
    "init_router",
]