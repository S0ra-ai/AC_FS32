'''
:brief 对话上下文管理器
:desc 维护多轮对话历史，支持创建、追加、查询、清除和修剪

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import uuid
import logging

logger = logging.getLogger(__name__)


class ContextManager:
    '''管理多会话的对话历史'''

    def __init__(self):
        self._conversations: dict[str, list[dict]] = {}

    def create_conversation(self) -> str:
        '''
        :brief 创建新对话并返回会话 ID
        :return: 新生成的 conversation_id
        '''
        conv_id = uuid.uuid4().hex[:16]
        self._conversations[conv_id] = []
        logger.debug("[Context] 创建会话: %s", conv_id)
        return conv_id

    def add_message(self, conversation_id: str, role: str, content: str) -> None:
        '''
        :brief 向指定会话追加一条消息
        :param conversation_id: 会话 ID
        :param role: 角色（user / assistant / system）
        :param content: 消息内容
        '''
        if conversation_id not in self._conversations:
            self._conversations[conversation_id] = []
        self._conversations[conversation_id].append({
            "role": role,
            "content": content,
        })

    def get_history(self, conversation_id: str) -> list[dict]:
        '''
        :brief 获取指定会话的完整消息历史
        :param conversation_id: 会话 ID
        :return: 消息列表
        '''
        return list(self._conversations.get(conversation_id, []))

    def clear(self, conversation_id: str) -> None:
        '''
        :brief 清空指定会话的历史记录
        :param conversation_id: 会话 ID
        '''
        if conversation_id in self._conversations:
            self._conversations[conversation_id] = []
            logger.debug("[Context] 已清空会话: %s", conversation_id)

    def trim(self, conversation_id: str, max_messages: int = 20) -> None:
        '''
        :brief 修剪会话历史，仅保留最近的 N 条消息
        :param conversation_id: 会话 ID
        :param max_messages: 保留的最大消息数量
        '''
        history = self._conversations.get(conversation_id)
        if history and len(history) > max_messages:
            self._conversations[conversation_id] = history[-max_messages:]
            logger.debug(
                "[Context] 会话 %s 已修剪至 %d 条", conversation_id, max_messages
            )

    def exists(self, conversation_id: str) -> bool:
        '''
        :brief 检查会话是否存在
        :param conversation_id: 会话 ID
        :return: 是否存在
        '''
        return conversation_id in self._conversations
