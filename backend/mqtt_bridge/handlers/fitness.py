'''
:brief 健身数据 MQTT 处理器
:desc 接收设备上报的运动训练数据，写入 exercise_sessions 表。

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)


def handle_fitness(device_id: str, payload: Dict[str, Any]) -> None:
    '''
    :brief 处理设备上报的运动数据
    :param device_id: 设备标识符
    :param payload: 运动数据 {"type": "situp", "reps": 15, "duration": 60, ...}
    '''
    from backend.database.session import SessionLocal
    from backend.database.models import Device, ExerciseSession

    db = SessionLocal()
    try:
        device = db.query(Device).filter(Device.device_id == device_id).first()
        if device is None:
            logger.warning("[Fitness] 未注册设备: %s，跳过", device_id)
            return

        session = ExerciseSession(
            device_id=device.id,
            user_id=payload.get("user_id"),
            class_name=payload.get("class_name"),
            task_name=payload.get("task_name"),
            exercise_type=payload.get("type", "unknown"),
            duration_sec=int(payload.get("duration", 0)),
            rep_count=int(payload.get("reps", 0)),
            avg_interval=float(payload.get("avg_interval", 0.0)),
            direction=payload.get("direction", "unknown"),
        )
        db.add(session)
        db.commit()
        logger.info("[Fitness] 已保存训练会话: device=%s type=%s reps=%d",
                     device_id, session.exercise_type, session.rep_count)
    except Exception as e:
        db.rollback()
        logger.error("[Fitness] 保存训练会话失败: %s", e)
    finally:
        db.close()
