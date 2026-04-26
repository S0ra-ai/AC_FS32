'''
:brief 设备事件处理器
:desc 接收设备上报的事件消息（错误、状态变更等），记录日志并存储关键事件。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import json
import logging
import asyncio
from datetime import datetime, timezone

from backend.database.session import SessionLocal
from backend.database.models import ActionResultRecord, Device, TelemetryRecord
from backend.streaming.ws_server import connection_manager

logger = logging.getLogger(__name__)

# 需要持久化存储的事件类型
_SIGNIFICANT_TYPES = {"error", "fatal", "warning", "reboot", "shutdown", "firmware_update"}


def handle_event(device_id: str, payload: dict) -> None:
    '''
    :brief 处理设备事件消息
    :param device_id: 设备标识符
    :param payload: 事件负载，应包含 type 字段
    '''
    event_type = payload.get("type", "unknown")
    message = payload.get("message", "")

    logger.info(
        "[Event] device=%s type=%s message=%s",
        device_id, event_type, message[:120],
    )

    if event_type == "action_result":
        _handle_action_result(device_id, payload)
        return

    # 仅持久化关键事件
    if event_type not in _SIGNIFICANT_TYPES:
        return

    db = SessionLocal()
    try:
        device = db.query(Device).filter(Device.device_id == device_id).first()
        if device is None:
            logger.debug("[Event] 未注册设备: %s，跳过存储", device_id)
            return

        # 更新心跳
        device.last_heartbeat = datetime.now(timezone.utc)

        # 将事件存为 TelemetryRecord（利用 extras 字段）
        record = TelemetryRecord(
            device_id=device.id,
            extras=json.dumps({
                "event_type": event_type,
                "message": message,
                "raw": payload,
            }, ensure_ascii=False),
        )
        db.add(record)
        db.commit()
        logger.info("[Event] 已存储关键事件 device=%s type=%s", device_id, event_type)

    except Exception as e:
        db.rollback()
        logger.error("[Event] 存储失败 device=%s: %s", device_id, e)
    finally:
        db.close()


def _handle_action_result(device_id: str, payload: dict) -> None:
    '''
    :brief 存储并广播机器人侧动作最终结果
    '''
    command_id = str(payload.get("command_id", "")).strip()
    if not command_id:
        logger.warning("[Event] action_result 缺少 command_id device=%s", device_id)
        return

    status = str(payload.get("status", "unknown"))
    op = str(payload.get("op", ""))
    message = str(payload.get("message", ""))
    db = SessionLocal()
    try:
        device = db.query(Device).filter(Device.device_id == device_id).first()
        if device is not None:
            device.last_heartbeat = datetime.now(timezone.utc)

        record = db.query(ActionResultRecord).filter(
            ActionResultRecord.command_id == command_id,
        ).first()
        if record is None:
            record = ActionResultRecord(
                command_id=command_id,
                device_id=device_id,
                action=op or "unknown",
                status=status,
                source="robot",
            )
            db.add(record)
        else:
            record.status = status
            record.result_message = message
            if op:
                record.action = op
            record.source = "robot"
        record.result_message = message
        if payload.get("observation") is not None:
            record.params_json = json.dumps({
                "observation": payload.get("observation"),
                "error_code": payload.get("error_code", ""),
                "elapsed_ms": payload.get("elapsed_ms", 0.0),
                "source_mode": payload.get("source_mode", "real"),
            }, ensure_ascii=False)
        db.commit()
        _broadcast_action_result(device_id, payload)
    except Exception as e:
        db.rollback()
        logger.error("[Event] action_result 存储失败 device=%s command_id=%s: %s", device_id, command_id, e)
    finally:
        db.close()


def _broadcast_action_result(device_id: str, payload: dict) -> None:
    '''
    :brief 向产品 WebSocket 客户端广播动作结果
    '''
    if connection_manager.get_client_count(device_id) == 0:
        return
    message = {
        "type": "action_result",
        "device_id": device_id,
        "data": payload,
    }
    try:
        asyncio.run(connection_manager.broadcast(device_id, message))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(connection_manager.broadcast(device_id, message))
        finally:
            loop.close()
