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
from datetime import datetime, timezone

from backend.database.session import SessionLocal
from backend.database.models import Device, TelemetryRecord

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
