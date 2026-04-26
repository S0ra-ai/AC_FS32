'''
:brief 对话模块数据模型
:desc 定义对话请求/响应、命令动作、语音请求等 Pydantic 模型

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from pydantic import BaseModel, Field
from typing import Optional


class CommandAction(BaseModel):
    '''机器人执行动作'''
    device_id: str
    action: str
    params: dict = {}
    status: str = "pending"
    command_id: Optional[str] = None
    result_message: Optional[str] = None


class ChatRequest(BaseModel):
    '''文本对话请求'''
    message: str
    device_id: Optional[str] = None
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None


class ChatResponse(BaseModel):
    '''对话响应'''
    reply: str
    conversation_id: str
    actions: list[CommandAction] = []


class VoiceRequest(BaseModel):
    '''语音对话请求（Base64 编码音频）'''
    audio_data: str = Field(..., description="Base64 编码的音频数据")
    format: str = "wav"
    device_id: Optional[str] = None


class ConversationHistory(BaseModel):
    '''对话历史记录'''
    messages: list[dict]
    conversation_id: str
