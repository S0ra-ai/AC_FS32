'''
:brief 健身模块 REST 路由
:desc 提供运动训练会话的 CRUD、统计聚合及排行榜端点。

:author AI
:date 2026/03/19
:version 2.0.0
:history
    2.0.0 - 2026/03/21
        :brief 新增用户级统计端点和公开运动类型列表
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.database.models import ExerciseSession, ExerciseType, User
from backend.database.session import get_db
from backend.fitness.schemas import (
    ExerciseSessionCreate,
    ExerciseSessionResponse,
    ExerciseStatsResponse,
    LeaderboardEntry,
)
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/exercise-types", response_model=ApiResponse)
def api_public_exercise_types(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取可用运动类型列表(仅活跃项目)
    :return 运动类型列表
    '''
    types = (
        db.query(ExerciseType)
        .filter(ExerciseType.status == "active")
        .order_by(ExerciseType.created_at)
        .all()
    )
    items = [
        {
            "id": t.id,
            "name": t.name,
            "unit": t.unit,
            "description": t.description,
        }
        for t in types
    ]
    return ApiResponse(data=items)


@router.get("/sessions", response_model=ApiResponse)
def api_query_sessions(
    device_id: Optional[str] = Query(None, description="设备 ID（可选，不传则查询所有设备）"),
    user_id: Optional[str] = Query(None, description="用户 ID"),
    class_name: Optional[str] = Query(None, description="班级名称"),
    task_name: Optional[str] = Query(None, description="任务名称"),
    exercise_type: Optional[str] = Query(None, description="运动类型"),
    start_time: Optional[datetime] = Query(None, description="起始时间 (ISO 8601)"),
    end_time: Optional[datetime] = Query(None, description="结束时间 (ISO 8601)"),
    limit: int = Query(50, ge=1, le=500, description="返回条数上限"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 查询运动训练会话
    :param device_id: 设备 ID
    :param exercise_type: 可选运动类型筛选
    :param start_time: 可选起始时间
    :param end_time: 可选结束时间
    :param limit: 返回条数上限
    :return 训练会话列表
    '''
    query = db.query(ExerciseSession)
    if device_id is not None:
        query = query.filter(ExerciseSession.device_id == device_id)

    if user_id is not None:
        query = query.filter(ExerciseSession.user_id == user_id)
    if class_name is not None:
        query = query.filter(ExerciseSession.class_name == class_name)
    if task_name is not None:
        query = query.filter(ExerciseSession.task_name == task_name)
    if exercise_type is not None:
        query = query.filter(ExerciseSession.exercise_type == exercise_type)
    if start_time is not None:
        query = query.filter(ExerciseSession.created_at >= start_time)
    if end_time is not None:
        query = query.filter(ExerciseSession.created_at <= end_time)

    records = query.order_by(ExerciseSession.created_at.desc()).limit(limit).all()

    items = [
        ExerciseSessionResponse(
            id=r.id,
            device_id=r.device_id,
            user_id=r.user_id,
            class_name=r.class_name,
            task_name=r.task_name,
            exercise_type=r.exercise_type,
            duration_sec=r.duration_sec,
            rep_count=r.rep_count,
            avg_interval=r.avg_interval,
            direction=r.direction,
            created_at=r.created_at,
        ).model_dump(mode="json")
        for r in records
    ]
    return ApiResponse(data=items)


@router.get("/stats", response_model=ApiResponse)
def api_user_stats(
    exercise_type: Optional[str] = Query(None, description="运动类型筛选"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取当前用户的运动统计(聚合所有设备)
    :param exercise_type: 可选运动类型筛选
    :return 聚合统计数据
    '''
    query = db.query(ExerciseSession).filter(ExerciseSession.user_id == current_user.id)

    if exercise_type is not None:
        query = query.filter(ExerciseSession.exercise_type == exercise_type)

    total_sessions = query.count()
    if total_sessions == 0:
        summary = ExerciseStatsResponse(
            device_id="all",
            exercise_type=exercise_type or "",
        )
        return ApiResponse(data=summary.model_dump())

    agg = query.with_entities(
        func.sum(ExerciseSession.rep_count),
        func.sum(ExerciseSession.duration_sec),
        func.max(ExerciseSession.rep_count),
        func.avg(ExerciseSession.rep_count),
    ).first()

    summary = ExerciseStatsResponse(
        device_id="all",
        total_sessions=total_sessions,
        total_reps=int(agg[0] or 0),
        total_duration_sec=int(agg[1] or 0),
        best_count=int(agg[2] or 0),
        avg_count=round(float(agg[3] or 0), 1),
        exercise_type=exercise_type or "",
    )
    return ApiResponse(data=summary.model_dump())


@router.get("/stats/{device_id}", response_model=ApiResponse)
def api_exercise_stats(
    device_id: str,
    exercise_type: Optional[str] = Query(None, description="运动类型筛选"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取设备运动统计摘要
    :param device_id: 设备 ID
    :param exercise_type: 可选运动类型筛选
    :return 聚合统计数据
    '''
    query = db.query(ExerciseSession).filter(ExerciseSession.device_id == device_id)

    if exercise_type is not None:
        query = query.filter(ExerciseSession.exercise_type == exercise_type)

    total_sessions = query.count()
    if total_sessions == 0:
        summary = ExerciseStatsResponse(
            device_id=device_id,
            exercise_type=exercise_type or "",
        )
        return ApiResponse(data=summary.model_dump())

    agg = query.with_entities(
        func.sum(ExerciseSession.rep_count),
        func.sum(ExerciseSession.duration_sec),
        func.max(ExerciseSession.rep_count),
        func.avg(ExerciseSession.rep_count),
    ).first()

    summary = ExerciseStatsResponse(
        device_id=device_id,
        total_sessions=total_sessions,
        total_reps=int(agg[0] or 0),
        total_duration_sec=int(agg[1] or 0),
        best_count=int(agg[2] or 0),
        avg_count=round(float(agg[3] or 0), 1),
        exercise_type=exercise_type or "",
    )
    return ApiResponse(data=summary.model_dump())


@router.get("/leaderboard", response_model=ApiResponse)
def api_leaderboard(
    exercise_type: str = Query("situp", description="运动类型"),
    limit: int = Query(10, ge=1, le=100, description="排行榜人数上限"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 获取排行榜
    :param exercise_type: 运动类型
    :param limit: 排行榜人数上限
    :return 按最佳成绩降序排列的排行榜
    '''
    rows = (
        db.query(
            ExerciseSession.device_id,
            ExerciseSession.user_id,
            User.username,
            ExerciseSession.class_name,
            func.max(ExerciseSession.rep_count).label("best_count"),
            func.count(ExerciseSession.id).label("total_sessions"),
        )
        .outerjoin(User, ExerciseSession.user_id == User.id)
        .filter(ExerciseSession.exercise_type == exercise_type)
        .group_by(ExerciseSession.device_id, ExerciseSession.user_id,
                  User.username, ExerciseSession.class_name)
        .order_by(func.max(ExerciseSession.rep_count).desc())
        .limit(limit)
        .all()
    )

    entries = [
        LeaderboardEntry(
            rank=idx + 1,
            device_id=row.device_id,
            username=row.username,
            class_name=row.class_name,
            best_count=row.best_count,
            total_sessions=row.total_sessions,
        ).model_dump()
        for idx, row in enumerate(rows)
    ]
    return ApiResponse(data=entries)


@router.post("/sessions", response_model=ApiResponse)
def api_create_session(
    body: ExerciseSessionCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    '''
    :brief 手动创建运动训练会话（测试/管理用）
    :param body: 训练会话数据
    :return 创建的训练会话
    '''
    session = ExerciseSession(
        device_id=body.device_id,
        user_id=body.user_id,
        class_name=body.class_name,
        task_name=body.task_name,
        exercise_type=body.exercise_type,
        duration_sec=body.duration_sec,
        rep_count=body.rep_count,
        avg_interval=body.avg_interval,
        direction=body.direction,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    result = ExerciseSessionResponse(
        id=session.id,
        device_id=session.device_id,
        user_id=session.user_id,
        class_name=session.class_name,
        task_name=session.task_name,
        exercise_type=session.exercise_type,
        duration_sec=session.duration_sec,
        rep_count=session.rep_count,
        avg_interval=session.avg_interval,
        direction=session.direction,
        created_at=session.created_at,
    ).model_dump(mode="json")

    logger.info("[Fitness] 手动创建会话: device=%s type=%s reps=%d",
                body.device_id, body.exercise_type, body.rep_count)
    return ApiResponse(message="训练会话已创建", data=result)
