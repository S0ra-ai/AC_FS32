'''
:brief 遥测数据处理器
:desc 接收设备遥测消息，写入数据库并更新设备心跳时间戳。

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
from typing import Any, Dict

from backend.database.session import SessionLocal
from backend.database.models import Device, TelemetryRecord

logger = logging.getLogger(__name__)


def handle_telemetry(device_id: str, payload: dict) -> None:
    '''
    :brief 处理遥测 / 状态消息
    :param device_id: 设备标识符
    :param payload: 消息负载，可包含 battery_mv, cpu_temp, imu_data 等字段
    '''
    db = SessionLocal()
    try:
        device = db.query(Device).filter(Device.device_id == device_id).first()
        if device is None:
            logger.debug("[Telemetry] 未注册设备: %s，跳过", device_id)
            return

        # 更新心跳
        device.is_online = True
        device.last_heartbeat = datetime.now(timezone.utc)

        # 存储遥测记录（仅当有实际数据时）
        battery_mv = payload.get("battery_mv")
        cpu_temp = payload.get("cpu_temp") or payload.get("cpu_percent")
        imu_data = payload.get("imu_data") or payload.get("imu")

        has_data = any(v is not None for v in (battery_mv, cpu_temp, imu_data))
        if has_data:
            # 将非标量字段序列化为 JSON 字符串
            imu_json = json.dumps(imu_data) if imu_data is not None else None

            # 收集额外字段
            known_keys = {"battery_mv", "cpu_temp", "cpu_percent", "imu_data",
                          "imu", "device_id", "timestamp", "online"}
            extras = {k: v for k, v in payload.items() if k not in known_keys}
            extras_json = json.dumps(extras, ensure_ascii=False) if extras else None

            record = TelemetryRecord(
                device_id=device.id,
                battery_mv=int(battery_mv) if battery_mv is not None else None,
                cpu_temp=float(cpu_temp) if cpu_temp is not None else None,
                imu_data=imu_json,
                extras=extras_json,
            )
            db.add(record)

        db.commit()
        logger.debug("[Telemetry] 已处理 device=%s", device_id)

    except Exception as e:
        db.rollback()
        logger.error("[Telemetry] 处理失败 device=%s: %s", device_id, e)
    finally:
        db.close()
