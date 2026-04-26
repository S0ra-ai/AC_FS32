'''
:brief 对话上下文管理器
:desc 维护多轮对话历史，支持内存缓存 + SQLite 持久化（写穿模式）

:author AC_FS32
:date 2026/03/19
:version 2.0.0
:history
    2.0.0 - 2026/03/21
        :brief 新增 DB 写穿持久化，内存优先/DB 回退
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import uuid
import logging
import json
from typing import Optional

logger = logging.getLogger(__name__)


class ContextManager:
    '''管理多会话的对话历史（内存缓存 + DB 持久化）'''

    def __init__(self, session_factory=None):
        '''
        :brief 初始化上下文管理器
        :param session_factory: SQLAlchemy SessionLocal 工厂（可选，为 None 时仅用内存）
        '''
        self._conversations: dict[str, list[dict]] = {}
        self._session_factory = session_factory

    def create_conversation(self, user_id: Optional[str] = None) -> str:
        '''
        :brief 创建新对话并返回会话 ID
        :param user_id: 关联用户 ID（可选）
        :return: 新生成的 conversation_id
        '''
        conv_id = uuid.uuid4().hex[:16]
        self._conversations[conv_id] = []
        logger.debug("[Context] 创建会话: %s (user=%s)", conv_id, user_id)
        return conv_id

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        user_id: Optional[str] = None,
        device_id: Optional[str] = None,
    ) -> None:
        '''
        :brief 向指定会话追加消息（内存 + DB 写穿）
        :param conversation_id: 会话 ID
        :param role: 角色（user / assistant / system）
        :param content: 消息内容
        :param user_id: 用户 ID（写 DB 时必需）
        :param device_id: 设备 ID（可选）
        '''
        if conversation_id not in self._conversations:
            self._conversations[conversation_id] = []
        self._conversations[conversation_id].append({
            "role": role,
            "content": content,
        })

        # 写穿到数据库
        if self._session_factory and user_id:
            try:
                self._persist_message(conversation_id, role, content, user_id, device_id)
            except Exception as e:
                logger.error("[Context] DB 写入失败: %s", e)

    def add_action_results(
        self,
        conversation_id: str,
        actions: list,
        user_id: Optional[str] = None,
        source: str = "conversation",
    ) -> None:
        '''
        :brief 写入对话动作受理结果，记录的是后端通道受理状态而非机器人执行成功
        '''
        if not self._session_factory or not user_id:
            return

        from backend.database.models import ActionResultRecord

        db = self._session_factory()
        try:
            for action in actions:
                command_id = getattr(action, "command_id", None) or uuid.uuid4().hex
                db.add(ActionResultRecord(
                    command_id=command_id,
                    user_id=user_id,
                    device_id=getattr(action, "device_id", None),
                    conversation_id=conversation_id,
                    action=getattr(action, "action", ""),
                    status=getattr(action, "status", "pending"),
                    params_json=json.dumps(getattr(action, "params", {}) or {}, ensure_ascii=False),
                    result_message=getattr(action, "result_message", None),
                    source=source,
                ))
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error("[Context] 动作结果 DB 写入失败: %s", e)
        finally:
            db.close()

    def _persist_message(
        self, conversation_id: str, role: str, content: str,
        user_id: str, device_id: Optional[str],
    ) -> None:
        '''
        :brief 将单条消息写入数据库
        '''
        from backend.database.models import ConversationMessage

        db = self._session_factory()
        try:
            msg = ConversationMessage(
                user_id=user_id,
                device_id=device_id,
                role=role,
                content=content,
                conversation_id=conversation_id,
            )
            db.add(msg)
            db.commit()
        finally:
            db.close()

    def get_history(self, conversation_id: str) -> list[dict]:
        '''
        :brief 获取指定会话的消息历史（内存优先，DB 回退）
        :param conversation_id: 会话 ID
        :return: 消息列表
        '''
        # 内存命中
        if conversation_id in self._conversations:
            return list(self._conversations[conversation_id])

        # DB 回退
        if self._session_factory:
            try:
                messages = self._load_from_db(conversation_id)
                if messages:
                    self._conversations[conversation_id] = messages
                    return list(messages)
            except Exception as e:
                logger.error("[Context] DB 读取失败: %s", e)

        return []

    def _load_from_db(self, conversation_id: str) -> list[dict]:
        '''
        :brief 从数据库加载会话历史
        '''
        from backend.database.models import ConversationMessage

        db = self._session_factory()
        try:
            rows = (
                db.query(ConversationMessage)
                .filter(ConversationMessage.conversation_id == conversation_id)
                .order_by(ConversationMessage.created_at.asc())
                .all()
            )
            return [{"role": r.role, "content": r.content} for r in rows]
        finally:
            db.close()

    def get_user_conversations(self, user_id: str, limit: int = 20) -> list[dict]:
        '''
        :brief 获取用户的会话列表（从 DB 查询）
        :param user_id: 用户 ID
        :param limit: 最大返回数
        :return: 会话列表 [{conversation_id, last_message, last_time, message_count}]
        '''
        if not self._session_factory:
            return []

        from sqlalchemy import func, desc
        from backend.database.models import ConversationMessage

        db = self._session_factory()
        try:
            # 子查询：每个 conversation_id 的最后消息时间和数量
            subq = (
                db.query(
                    ConversationMessage.conversation_id,
                    func.max(ConversationMessage.created_at).label("last_time"),
                    func.count(ConversationMessage.id).label("msg_count"),
                )
                .filter(ConversationMessage.user_id == user_id)
                .group_by(ConversationMessage.conversation_id)
                .subquery()
            )

            results = (
                db.query(subq)
                .order_by(desc(subq.c.last_time))
                .limit(limit)
                .all()
            )

            conversations = []
            for row in results:
                # 获取最后一条消息内容
                last_msg = (
                    db.query(ConversationMessage)
                    .filter(
                        ConversationMessage.conversation_id == row.conversation_id,
                        ConversationMessage.user_id == user_id,
                    )
                    .order_by(ConversationMessage.created_at.desc())
                    .first()
                )
                conversations.append({
                    "conversation_id": row.conversation_id,
                    "last_message": last_msg.content[:100] if last_msg else "",
                    "last_role": last_msg.role if last_msg else "",
                    "last_time": row.last_time.isoformat() if row.last_time else None,
                    "message_count": row.msg_count,
                })

            return conversations
        finally:
            db.close()

    def get_history_from_db(
        self, conversation_id: str, user_id: str, page: int = 1, limit: int = 50
    ) -> dict:
        '''
        :brief 从 DB 分页获取会话历史
        :param conversation_id: 会话 ID
        :param user_id: 用户 ID（权限校验）
        :param page: 页码
        :param limit: 每页条数
        :return: {messages, total, page, limit}
        '''
        if not self._session_factory:
            return {"messages": [], "total": 0, "page": page, "limit": limit}

        from backend.database.models import ConversationMessage

        db = self._session_factory()
        try:
            base_q = (
                db.query(ConversationMessage)
                .filter(
                    ConversationMessage.conversation_id == conversation_id,
                    ConversationMessage.user_id == user_id,
                )
            )
            total = base_q.count()
            rows = (
                base_q.order_by(ConversationMessage.created_at.asc())
                .offset((page - 1) * limit)
                .limit(limit)
                .all()
            )
            messages = [
                {
                    "id": r.id,
                    "role": r.role,
                    "content": r.content,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
            return {"messages": messages, "total": total, "page": page, "limit": limit}
        finally:
            db.close()

    def get_action_results(self, conversation_id: str, user_id: str, limit: int = 50) -> dict:
        '''
        :brief 获取会话关联的动作受理/失败记录
        :param conversation_id: 会话 ID
        :param user_id: 用户 ID（权限校验）
        :param limit: 最大返回条数
        :return: {actions, total}
        '''
        if not self._session_factory:
            return {"actions": [], "total": 0}

        from backend.database.models import ActionResultRecord

        db = self._session_factory()
        try:
            base_q = db.query(ActionResultRecord).filter(
                ActionResultRecord.conversation_id == conversation_id,
                ActionResultRecord.user_id == user_id,
            )
            total = base_q.count()
            rows = (
                base_q.order_by(ActionResultRecord.created_at.desc())
                .limit(limit)
                .all()
            )
            actions = [
                {
                    "id": r.id,
                    "command_id": r.command_id,
                    "action": r.action,
                    "status": r.status,
                    "result_message": r.result_message,
                    "params": json.loads(r.params_json) if r.params_json else {},
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
            return {"actions": actions, "total": total}
        finally:
            db.close()

    def delete_conversation(self, conversation_id: str, user_id: str) -> int:
        '''
        :brief 从 DB 删除整个会话
        :param conversation_id: 会话 ID
        :param user_id: 用户 ID（权限校验）
        :return: 删除的消息数
        '''
        # 清内存
        self._conversations.pop(conversation_id, None)

        if not self._session_factory:
            return 0

        from backend.database.models import ConversationMessage

        db = self._session_factory()
        try:
            count = (
                db.query(ConversationMessage)
                .filter(
                    ConversationMessage.conversation_id == conversation_id,
                    ConversationMessage.user_id == user_id,
                )
                .delete()
            )
            db.commit()
            logger.debug("[Context] 已删除会话 %s (%d 条消息)", conversation_id, count)
            return count
        finally:
            db.close()

    def clear(self, conversation_id: str, user_id: Optional[str] = None) -> None:
        '''
        :brief 清空指定会话的历史记录（内存 + DB）
        :param conversation_id: 会话 ID
        :param user_id: 用户 ID（有则清 DB）
        '''
        if conversation_id in self._conversations:
            self._conversations[conversation_id] = []
            logger.debug("[Context] 已清空内存会话: %s", conversation_id)

        if self._session_factory and user_id:
            self.delete_conversation(conversation_id, user_id)

    def trim(self, conversation_id: str, max_messages: int = 20) -> None:
        '''
        :brief 修剪内存中的会话历史（仅修剪内存缓存，DB 保留完整记录）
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
        :brief 检查会话是否存在（内存或 DB）
        :param conversation_id: 会话 ID
        :return: 是否存在
        '''
        if conversation_id in self._conversations:
            return True

        # DB 回退检查
        if self._session_factory:
            try:
                from backend.database.models import ConversationMessage
                db = self._session_factory()
                try:
                    count = (
                        db.query(ConversationMessage)
                        .filter(ConversationMessage.conversation_id == conversation_id)
                        .limit(1)
                        .count()
                    )
                    return count > 0
                finally:
                    db.close()
            except Exception:
                pass

        return False
