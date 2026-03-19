'''
:brief 遥测数据存储与查询
:desc 提供遥测记录检索、设备摘要统计及过期数据清理功能。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.analytics.schemas import TelemetrySummary
from backend.database.models import Device, TelemetryRecord

logger = logging.getLogger(__name__)


def query_telemetry(
    db: Session,
    device_id: str,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = 100,
) -> List[TelemetryRecord]:
    '''
    :brief 查询设备遥测记录
    :param db: 数据库会话
    :param device_id: 设备 device_id 标识
    :param start: 起始时间（含）
    :param end: 结束时间（含）
    :param limit: 返回条数上限
    :return 遥测记录列表（按时间倒序）
    '''
    # 先查设备内部主键
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        return []

    query = db.query(TelemetryRecord).filter(TelemetryRecord.device_id == device.id)

    if start is not None:
        query = query.filter(TelemetryRecord.timestamp >= start)
    if end is not None:
        query = query.filter(TelemetryRecord.timestamp <= end)

    return query.order_by(TelemetryRecord.timestamp.desc()).limit(limit).all()


def get_device_summary(db: Session, device_id: str) -> TelemetrySummary:
    '''
    :brief 获取设备遥测统计摘要
    :param db: 数据库会话
    :param device_id: 设备 device_id 标识
    :return TelemetrySummary
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        return TelemetrySummary(
            device_id=device_id,
            avg_battery=0.0,
            min_battery=0.0,
            record_count=0,
            online_duration_s=0.0,
        )

    # 电池统计
    stats = (
        db.query(
            func.avg(TelemetryRecord.battery_mv),
            func.min(TelemetryRecord.battery_mv),
            func.count(TelemetryRecord.id),
        )
        .filter(
            TelemetryRecord.device_id == device.id,
            TelemetryRecord.battery_mv.isnot(None),
        )
        .first()
    )

    avg_battery = float(stats[0]) if stats[0] is not None else 0.0
    min_battery = float(stats[1]) if stats[1] is not None else 0.0
    record_count = stats[2] or 0

    # 在线时长估算：首条到末条遥测记录的时间跨度
    first_ts = (
        db.query(func.min(TelemetryRecord.timestamp))
        .filter(TelemetryRecord.device_id == device.id)
        .scalar()
    )
    last_ts = (
        db.query(func.max(TelemetryRecord.timestamp))
        .filter(TelemetryRecord.device_id == device.id)
        .scalar()
    )

    if first_ts and last_ts:
        online_duration_s = (last_ts - first_ts).total_seconds()
    else:
        online_duration_s = 0.0

    return TelemetrySummary(
        device_id=device_id,
        avg_battery=round(avg_battery, 1),
        min_battery=round(min_battery, 1),
        record_count=record_count,
        online_duration_s=round(online_duration_s, 1),
    )


def cleanup_old_records(db: Session, days: int = 30) -> int:
    '''
    :brief 清理过期遥测记录
    :param db: 数据库会话
    :param days: 保留天数，超出部分将被删除
    :return 已删除记录数
    '''
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    count = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.timestamp < cutoff)
        .delete(synchronize_session="fetch")
    )
    db.commit()
    logger.info("[Analytics] 已清理 %d 条过期遥测记录 (>%d 天)", count, days)
    return count
