'''
:brief 分析模块 REST 路由
:desc 提供遥测数据查询、设备摘要及数据清理端点。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.database.models import User
from backend.database.session import get_db
from backend.analytics.schemas import TelemetrySummary
from backend.analytics.telemetry_store import (
    cleanup_old_records,
    get_device_summary,
    query_telemetry,
)
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/telemetry", response_model=ApiResponse)
def api_query_telemetry(
    device_id: str = Query(..., description="设备 ID"),
    start_time: Optional[datetime] = Query(None, description="起始时间 (ISO 8601)"),
    end_time: Optional[datetime] = Query(None, description="结束时间 (ISO 8601)"),
    limit: int = Query(100, ge=1, le=1000, description="返回条数上限"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询遥测数据
    :param device_id: 设备 ID
    :param start_time: 可选起始时间
    :param end_time: 可选结束时间
    :param limit: 返回条数上限
    :return 遥测记录列表
    '''
    records = query_telemetry(db, device_id, start=start_time, end=end_time, limit=limit)
    items = [
        {
            "id": r.id,
            "device_id": r.device_id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "battery_mv": r.battery_mv,
            "cpu_temp": r.cpu_temp,
            "imu_data": r.imu_data,
            "extras": r.extras,
        }
        for r in records
    ]
    return ApiResponse(data=items)


@router.get("/summary/{device_id}", response_model=ApiResponse)
def api_device_summary(
    device_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取设备遥测摘要
    :param device_id: 设备 ID
    :return 遥测统计摘要
    '''
    summary = get_device_summary(db, device_id)
    return ApiResponse(data=summary.model_dump())


@router.delete("/cleanup", response_model=ApiResponse)
def api_cleanup_telemetry(
    days: int = Query(30, ge=1, description="保留天数"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    '''
    :brief 清理过期遥测数据（仅管理员）
    :param days: 保留天数
    :return 已删除记录数
    '''
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅管理员可执行清理操作",
        )
    deleted = cleanup_old_records(db, days=days)
    return ApiResponse(message=f"已清理 {deleted} 条过期记录", data={"deleted": deleted})
