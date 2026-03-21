'''
:brief 成就系统路由
:desc 提供用户成就查询、可用成就列表及成就检查解锁端点。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

import logging
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.achievements.schemas import AchievementAvailable, AchievementResponse
from backend.auth.jwt_handler import get_current_user
from backend.database.models import Achievement, ExerciseSession, User
from backend.database.session import get_db
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()

# 预定义成就规则
_ACHIEVEMENT_DEFS = [
    {
        "type": "first_exercise",
        "title": "初次锻炼",
        "description": "完成第一次运动训练",
        "icon": "🎯",
    },
    {
        "type": "streak_3",
        "title": "三天连续",
        "description": "连续 3 天进行运动训练",
        "icon": "🔥",
    },
    {
        "type": "streak_7",
        "title": "周周不断",
        "description": "连续 7 天进行运动训练",
        "icon": "💪",
    },
    {
        "type": "total_10",
        "title": "十次训练",
        "description": "累计完成 10 次运动训练",
        "icon": "⭐",
    },
    {
        "type": "total_50",
        "title": "五十次训练",
        "description": "累计完成 50 次运动训练",
        "icon": "🌟",
    },
    {
        "type": "total_100",
        "title": "百次训练",
        "description": "累计完成 100 次运动训练",
        "icon": "👑",
    },
    {
        "type": "pushup_master",
        "title": "俯卧撑达人",
        "description": "单次俯卧撑最佳成绩达到 50 个",
        "icon": "💎",
    },
    {
        "type": "situp_master",
        "title": "仰卧起坐达人",
        "description": "单次仰卧起坐最佳成绩达到 50 个",
        "icon": "💎",
    },
]


def _check_streak(db: Session, user_id: str, required_days: int) -> bool:
    '''
    :brief 检查连续锻炼天数
    :param db: 数据库会话
    :param user_id: 用户 ID
    :param required_days: 需要的连续天数
    :return 是否满足连续天数
    '''
    now = datetime.now(timezone.utc)
    # 获取用户最近的运动日期（去重按天）
    rows = (
        db.query(func.date(ExerciseSession.created_at).label("day"))
        .filter(ExerciseSession.user_id == user_id)
        .group_by(func.date(ExerciseSession.created_at))
        .order_by(func.date(ExerciseSession.created_at).desc())
        .limit(required_days + 1)
        .all()
    )

    if len(rows) < required_days:
        return False

    # 检查是否连续
    dates = sorted([r.day for r in rows], reverse=True)
    streak = 1
    for i in range(1, len(dates)):
        prev = dates[i - 1] if isinstance(dates[i - 1], datetime) else datetime.strptime(str(dates[i - 1]), "%Y-%m-%d")
        curr = dates[i] if isinstance(dates[i], datetime) else datetime.strptime(str(dates[i]), "%Y-%m-%d")
        if (prev - curr).days == 1:
            streak += 1
            if streak >= required_days:
                return True
        else:
            streak = 1

    return streak >= required_days


def _run_achievement_check(db: Session, user: User) -> List[str]:
    '''
    :brief 执行成就检查并解锁新成就
    :param db: 数据库会话
    :param user: 当前用户
    :return 新解锁的成就类型列表
    '''
    existing_types = {
        a.type for a in db.query(Achievement.type).filter(Achievement.user_id == user.id).all()
    }

    total_sessions = db.query(ExerciseSession).filter(ExerciseSession.user_id == user.id).count()

    best_pushup = db.query(func.max(ExerciseSession.rep_count)).filter(
        ExerciseSession.user_id == user.id,
        ExerciseSession.exercise_type == "pushup",
    ).scalar() or 0

    best_situp = db.query(func.max(ExerciseSession.rep_count)).filter(
        ExerciseSession.user_id == user.id,
        ExerciseSession.exercise_type == "situp",
    ).scalar() or 0

    newly_unlocked = []

    checks = {
        "first_exercise": total_sessions >= 1,
        "total_10": total_sessions >= 10,
        "total_50": total_sessions >= 50,
        "total_100": total_sessions >= 100,
        "pushup_master": best_pushup >= 50,
        "situp_master": best_situp >= 50,
        "streak_3": _check_streak(db, user.id, 3),
        "streak_7": _check_streak(db, user.id, 7),
    }

    for achievement_type, condition in checks.items():
        if achievement_type not in existing_types and condition:
            # 查找定义
            defn = next((d for d in _ACHIEVEMENT_DEFS if d["type"] == achievement_type), None)
            if defn:
                achievement = Achievement(
                    user_id=user.id,
                    type=defn["type"],
                    title=defn["title"],
                    description=defn["description"],
                    icon=defn["icon"],
                )
                db.add(achievement)
                newly_unlocked.append(achievement_type)
                logger.info("[Achievement] 用户 %s 解锁成就: %s", user.username, defn["title"])

    if newly_unlocked:
        db.commit()

    return newly_unlocked


@router.get("", response_model=ApiResponse)
def api_my_achievements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取当前用户已获得的成就列表
    '''
    achievements = (
        db.query(Achievement)
        .filter(Achievement.user_id == current_user.id)
        .order_by(Achievement.earned_at.desc())
        .all()
    )
    items = [AchievementResponse.model_validate(a).model_dump(mode="json") for a in achievements]
    return ApiResponse(data=items)


@router.get("/available", response_model=ApiResponse)
def api_available_achievements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取所有可获得成就及当前解锁状态
    '''
    earned = {
        a.type: a for a in
        db.query(Achievement).filter(Achievement.user_id == current_user.id).all()
    }

    items = []
    for defn in _ACHIEVEMENT_DEFS:
        a = earned.get(defn["type"])
        items.append(AchievementAvailable(
            type=defn["type"],
            title=defn["title"],
            description=defn["description"],
            icon=defn["icon"],
            unlocked=a is not None,
            earned_at=a.earned_at if a else None,
        ).model_dump(mode="json"))

    return ApiResponse(data=items)


@router.post("/check", response_model=ApiResponse)
def api_check_achievements(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 触发当前用户的成就检查
    :return 新解锁的成就列表
    '''
    newly_unlocked = _run_achievement_check(db, current_user)

    if newly_unlocked:
        # 返回新解锁的成就详情
        new_achievements = (
            db.query(Achievement)
            .filter(Achievement.user_id == current_user.id, Achievement.type.in_(newly_unlocked))
            .all()
        )
        items = [AchievementResponse.model_validate(a).model_dump(mode="json") for a in new_achievements]
        return ApiResponse(message=f"恭喜！解锁了 {len(newly_unlocked)} 个新成就", data=items)

    return ApiResponse(message="暂无新成就解锁", data=[])
