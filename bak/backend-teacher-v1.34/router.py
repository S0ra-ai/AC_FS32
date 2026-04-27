'''
:brief 教师端路由
:desc 提供教师查看学生、管理任务、查看统计等端点。
     仅限 teacher 或 admin 角色访问。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.database.models import (
    Class,
    ExerciseType,
    Student,
    Task,
    Teacher,
    User,
)
from backend.database.session import get_db
from backend.schemas.common import ApiResponse
from backend.teacher.schemas import ClassStats, StudentBrief, TaskCreate, TaskResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ── 工具函数 ─────────────────────────────────────────────────

def _require_teacher_role(user: User) -> None:
    '''
    :brief 校验当前用户是否具有教师或管理员角色
    :raises HTTPException: 非教师/管理员返回 403
    '''
    if user.role not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="仅教师或管理员可访问")


def _get_teacher(db: Session, user: User) -> Teacher:
    '''
    :brief 根据用户获取教师档案
    :raises HTTPException: 教师档案不存在返回 404
    '''
    teacher = db.query(Teacher).filter(Teacher.user_id == user.id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="未找到教师档案，请联系管理员")
    return teacher


# ── 学生列表 ─────────────────────────────────────────────────

@router.get("/students", response_model=ApiResponse)
def api_teacher_students(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取教师所管班级的学生列表
    '''
    _require_teacher_role(current_user)
    teacher = _get_teacher(db, current_user)

    # 获取该教师管理的所有班级
    class_ids = [c.id for c in db.query(Class).filter(Class.head_teacher_id == teacher.id).all()]

    if not class_ids:
        return ApiResponse(data=[])

    students = (
        db.query(Student)
        .filter(Student.class_id.in_(class_ids))
        .order_by(Student.name)
        .all()
    )
    items = [StudentBrief.model_validate(s).model_dump(mode="json") for s in students]
    return ApiResponse(data=items)


# ── 运动项目 ─────────────────────────────────────────────────

@router.get("/exercise-types", response_model=ApiResponse)
def api_teacher_exercise_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取可用（active）运动项目列表
    '''
    _require_teacher_role(current_user)

    types = db.query(ExerciseType).filter(ExerciseType.status == "active").order_by(ExerciseType.name).all()
    items = [{"id": t.id, "name": t.name, "unit": t.unit} for t in types]
    return ApiResponse(data=items)


# ── 任务管理 ─────────────────────────────────────────────────

@router.post("/tasks", response_model=ApiResponse)
def api_create_task(
    body: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 教师创建任务
    '''
    _require_teacher_role(current_user)
    teacher = _get_teacher(db, current_user)

    if body.student_id:
        student = db.query(Student).filter(Student.id == body.student_id).first()
        if student is None:
            raise HTTPException(status_code=404, detail="学生不存在")

    task = Task(
        title=body.title,
        teacher_id=teacher.id,
        student_id=body.student_id,
        device_id=body.device_id,
        exercise_type=body.exercise_type,
        target_count=body.target_count,
        unit=body.unit,
        weight=body.weight,
        deadline=body.deadline,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    logger.info("[Teacher] 教师 %s 创建任务: %s", teacher.name, body.title)
    return ApiResponse(message="任务已创建", data=TaskResponse.model_validate(task).model_dump(mode="json"))


@router.get("/tasks", response_model=ApiResponse)
def api_teacher_tasks(
    task_status: Optional[str] = Query(None, alias="status", description="状态筛选: pending/completed/expired"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 查询教师的任务列表
    '''
    _require_teacher_role(current_user)
    teacher = _get_teacher(db, current_user)

    query = db.query(Task).filter(Task.teacher_id == teacher.id)
    if task_status:
        query = query.filter(Task.status == task_status)

    tasks = query.order_by(Task.created_at.desc()).all()
    items = [TaskResponse.model_validate(t).model_dump(mode="json") for t in tasks]
    return ApiResponse(data=items)


# ── 统计 ─────────────────────────────────────────────────────

@router.get("/stats", response_model=ApiResponse)
def api_teacher_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 教师班级统计：每个班级的学生数、任务数、已完成任务数
    '''
    _require_teacher_role(current_user)
    teacher = _get_teacher(db, current_user)

    classes = db.query(Class).filter(Class.head_teacher_id == teacher.id).all()

    stats = []
    for cls in classes:
        student_count = db.query(Student).filter(Student.class_id == cls.id).count()

        # 获取该班级学生的 ID 列表，统计任务
        student_ids = [s.id for s in db.query(Student.id).filter(Student.class_id == cls.id).all()]
        task_count = 0
        completed_count = 0
        if student_ids:
            task_count = db.query(Task).filter(
                Task.teacher_id == teacher.id,
                Task.student_id.in_(student_ids),
            ).count()
            completed_count = db.query(Task).filter(
                Task.teacher_id == teacher.id,
                Task.student_id.in_(student_ids),
                Task.status == "completed",
            ).count()

        stats.append(ClassStats(
            class_id=cls.id,
            class_name=cls.name,
            student_count=student_count,
            task_count=task_count,
            completed_task_count=completed_count,
        ).model_dump())

    return ApiResponse(data=stats)
