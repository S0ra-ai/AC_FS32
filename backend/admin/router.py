'''
:brief 管理后台路由
:desc 提供用户、教师、班级、学生、运动项目、操作日志及仪表盘管理端点。
     所有端点仅限 admin 角色访问。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

import logging
import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from passlib.context import CryptContext
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.admin.schemas import (
    BindTeacherRequest,
    ClassCreate,
    ClassResponse,
    ClassUpdate,
    DashboardStats,
    ExerciseTypeCreate,
    ExerciseTypeResponse,
    ExerciseTypeUpdate,
    StudentCreate,
    StudentResponse,
    TransferRequest,
    TeacherCreate,
    TeacherResponse,
    TeacherUpdate,
    UserListItem,
    UserUpdateRequest,
)
from backend.auth.jwt_handler import get_current_user
from backend.database.models import (
    AdminLog,
    Class,
    ExerciseSession,
    ExerciseType,
    Student,
    Task,
    Teacher,
    User,
)
from backend.database.session import get_db
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ── 工具函数 ─────────────────────────────────────────────────

def _require_admin(user: User) -> None:
    '''
    :brief 校验当前用户是否为管理员
    :raises HTTPException: 非管理员返回 403
    '''
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="仅管理员可执行此操作")


def _log_action(db: Session, user: User, action_type: str, target: str,
                detail: Optional[str] = None) -> None:
    '''
    :brief 记录管理操作日志
    '''
    entry = AdminLog(
        operator_id=user.id,
        operator_name=user.username,
        action_type=action_type,
        target=target,
        detail=detail,
    )
    db.add(entry)


def _random_password(length: int = 12) -> str:
    '''
    :brief 生成随机密码
    '''
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


# ── 仪表盘 ───────────────────────────────────────────────────

@router.get("/dashboard", response_model=ApiResponse)
def api_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 管理后台仪表盘统计
    :return 学生数、活跃学生数、教师数、班级数、7 天签到趋势
    '''
    _require_admin(current_user)

    student_count = db.query(Student).count()
    active_student_count = db.query(Student).filter(Student.status == "active").count()
    teacher_count = db.query(Teacher).filter(Teacher.status == "active").count()
    class_count = db.query(Class).count()

    # 7 天签到趋势：按天统计 ExerciseSession 记录数
    now = datetime.now(timezone.utc)
    trend = []
    for i in range(6, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count = db.query(ExerciseSession).filter(
            ExerciseSession.created_at >= day_start,
            ExerciseSession.created_at < day_end,
        ).count()
        trend.append({"date": day_start.strftime("%Y-%m-%d"), "count": count})

    stats = DashboardStats(
        student_count=student_count,
        active_student_count=active_student_count,
        teacher_count=teacher_count,
        class_count=class_count,
        checkin_trend=trend,
    )
    return ApiResponse(data=stats.model_dump())


# ── 用户管理 ─────────────────────────────────────────────────

@router.get("/users", response_model=ApiResponse)
def api_list_users(
    search: Optional[str] = Query(None, description="搜索用户名"),
    role: Optional[str] = Query(None, description="角色筛选"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 分页查询用户列表
    '''
    _require_admin(current_user)

    query = db.query(User)
    if search:
        query = query.filter(User.username.contains(search))
    if role:
        query = query.filter(User.role == role)

    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    items = [UserListItem.model_validate(u).model_dump(mode="json") for u in users]
    return ApiResponse(data={"items": items, "total": total, "page": page, "per_page": per_page})


@router.get("/users/{user_id}", response_model=ApiResponse)
def api_get_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取用户详情
    '''
    _require_admin(current_user)

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")

    return ApiResponse(data=UserListItem.model_validate(user).model_dump(mode="json"))


@router.put("/users/{user_id}", response_model=ApiResponse)
def api_update_user(
    user_id: str,
    body: UserUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 更新用户角色/状态
    '''
    _require_admin(current_user)

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")

    changes = []
    if body.role is not None:
        changes.append(f"角色: {user.role} → {body.role}")
        user.role = body.role
    if body.is_active is not None:
        changes.append(f"状态: {'启用' if body.is_active else '禁用'}")
        user.is_active = body.is_active

    _log_action(db, current_user, "更新用户", user.username, "; ".join(changes))
    db.commit()

    return ApiResponse(message="用户已更新", data=UserListItem.model_validate(user).model_dump(mode="json"))


@router.delete("/users/{user_id}", response_model=ApiResponse)
def api_delete_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 删除用户
    '''
    _require_admin(current_user)

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="不能删除自己的账户")

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")

    username = user.username
    db.delete(user)
    _log_action(db, current_user, "删除用户", username)
    db.commit()

    return ApiResponse(message=f"用户 {username} 已删除")


@router.post("/users/{user_id}/reset-password", response_model=ApiResponse)
def api_reset_user_password(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 重置用户密码
    :return 新密码
    '''
    _require_admin(current_user)

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")

    new_password = _random_password()
    user.password_hash = _pwd_context.hash(new_password)
    _log_action(db, current_user, "重置密码", user.username)
    db.commit()

    return ApiResponse(message="密码已重置", data={"new_password": new_password})


# ── 教师管理 ─────────────────────────────────────────────────

@router.get("/teachers", response_model=ApiResponse)
def api_list_teachers(
    search: Optional[str] = Query(None, description="搜索姓名/工号"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 查询教师列表
    '''
    _require_admin(current_user)

    query = db.query(Teacher)
    if search:
        query = query.filter(
            (Teacher.name.contains(search)) | (Teacher.employee_id.contains(search))
        )

    teachers = query.order_by(Teacher.created_at.desc()).all()
    items = [TeacherResponse.model_validate(t).model_dump(mode="json") for t in teachers]
    return ApiResponse(data=items)


@router.post("/teachers", response_model=ApiResponse)
def api_create_teacher(
    body: TeacherCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 创建教师（可同时创建登录账户）
    '''
    _require_admin(current_user)

    # 检查工号唯一性
    existing = db.query(Teacher).filter(Teacher.employee_id == body.employee_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="工号已存在")

    user_id = None
    if body.username:
        # 同时创建登录账户
        if not body.password:
            raise HTTPException(status_code=400, detail="创建账户时密码必填")
        existing_user = db.query(User).filter(User.username == body.username).first()
        if existing_user:
            raise HTTPException(status_code=409, detail="用户名已存在")

        user = User(
            username=body.username,
            password_hash=_pwd_context.hash(body.password),
            role="teacher",
            is_active=True,
        )
        db.add(user)
        db.flush()
        user_id = user.id

    teacher = Teacher(
        user_id=user_id,
        name=body.name,
        employee_id=body.employee_id,
        phone=body.phone,
    )
    db.add(teacher)
    _log_action(db, current_user, "新增教师", f"{body.name} ({body.employee_id})")
    db.commit()
    db.refresh(teacher)

    return ApiResponse(message="教师已创建", data=TeacherResponse.model_validate(teacher).model_dump(mode="json"))


@router.put("/teachers/{teacher_id}", response_model=ApiResponse)
def api_update_teacher(
    teacher_id: str,
    body: TeacherUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 更新教师信息
    '''
    _require_admin(current_user)

    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="教师不存在")

    if body.name is not None:
        teacher.name = body.name
    if body.phone is not None:
        teacher.phone = body.phone
    if body.status is not None:
        teacher.status = body.status

    _log_action(db, current_user, "更新教师", teacher.name)
    db.commit()

    return ApiResponse(message="教师已更新", data=TeacherResponse.model_validate(teacher).model_dump(mode="json"))


@router.post("/teachers/{teacher_id}/reset-password", response_model=ApiResponse)
def api_reset_teacher_password(
    teacher_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 重置教师登录密码
    '''
    _require_admin(current_user)

    teacher = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="教师不存在")
    if teacher.user_id is None:
        raise HTTPException(status_code=400, detail="该教师未关联登录账户")

    user = db.query(User).filter(User.id == teacher.user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="关联用户不存在")

    new_password = _random_password()
    user.password_hash = _pwd_context.hash(new_password)
    _log_action(db, current_user, "重置教师密码", teacher.name)
    db.commit()

    return ApiResponse(message="密码已重置", data={"new_password": new_password})


# ── 班级管理 ─────────────────────────────────────────────────

@router.get("/classes", response_model=ApiResponse)
def api_list_classes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 查询班级列表
    '''
    _require_admin(current_user)

    classes = db.query(Class).order_by(Class.grade, Class.name).all()
    items = [ClassResponse.model_validate(c).model_dump(mode="json") for c in classes]
    return ApiResponse(data=items)


@router.post("/classes", response_model=ApiResponse)
def api_create_class(
    body: ClassCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 创建班级
    '''
    _require_admin(current_user)

    existing = db.query(Class).filter(Class.name == body.name).first()
    if existing:
        raise HTTPException(status_code=409, detail="班级名称已存在")

    if body.head_teacher_id:
        teacher = db.query(Teacher).filter(Teacher.id == body.head_teacher_id).first()
        if teacher is None:
            raise HTTPException(status_code=404, detail="班主任不存在")

    cls = Class(name=body.name, grade=body.grade, head_teacher_id=body.head_teacher_id)
    db.add(cls)
    _log_action(db, current_user, "创建班级", body.name)
    db.commit()
    db.refresh(cls)

    return ApiResponse(message="班级已创建", data=ClassResponse.model_validate(cls).model_dump(mode="json"))


@router.put("/classes/{class_id}", response_model=ApiResponse)
def api_update_class(
    class_id: str,
    body: ClassUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 更新班级信息
    '''
    _require_admin(current_user)

    cls = db.query(Class).filter(Class.id == class_id).first()
    if cls is None:
        raise HTTPException(status_code=404, detail="班级不存在")

    if body.name is not None:
        dup = db.query(Class).filter(Class.name == body.name, Class.id != class_id).first()
        if dup:
            raise HTTPException(status_code=409, detail="班级名称已存在")
        cls.name = body.name
    if body.grade is not None:
        cls.grade = body.grade

    _log_action(db, current_user, "更新班级", cls.name)
    db.commit()

    return ApiResponse(message="班级已更新", data=ClassResponse.model_validate(cls).model_dump(mode="json"))


@router.get("/classes/{class_id}/students", response_model=ApiResponse)
def api_class_students(
    class_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 获取班级学生列表
    '''
    _require_admin(current_user)

    cls = db.query(Class).filter(Class.id == class_id).first()
    if cls is None:
        raise HTTPException(status_code=404, detail="班级不存在")

    students = db.query(Student).filter(Student.class_id == class_id).order_by(Student.name).all()
    items = [StudentResponse.model_validate(s).model_dump(mode="json") for s in students]
    return ApiResponse(data=items)


@router.put("/classes/{class_id}/teacher", response_model=ApiResponse)
def api_bind_class_teacher(
    class_id: str,
    body: BindTeacherRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 绑定班主任
    '''
    _require_admin(current_user)

    cls = db.query(Class).filter(Class.id == class_id).first()
    if cls is None:
        raise HTTPException(status_code=404, detail="班级不存在")

    teacher = db.query(Teacher).filter(Teacher.id == body.teacher_id).first()
    if teacher is None:
        raise HTTPException(status_code=404, detail="教师不存在")

    cls.head_teacher_id = body.teacher_id
    _log_action(db, current_user, "绑定班主任", f"{cls.name} ← {teacher.name}")
    db.commit()

    return ApiResponse(message="班主任已绑定", data=ClassResponse.model_validate(cls).model_dump(mode="json"))


# ── 学生管理 ─────────────────────────────────────────────────

@router.get("/students", response_model=ApiResponse)
def api_list_students(
    search: Optional[str] = Query(None, description="搜索姓名/学号"),
    class_id: Optional[str] = Query(None, description="班级 ID"),
    student_status: Optional[str] = Query(None, alias="status", description="状态筛选"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 分页查询学生列表
    '''
    _require_admin(current_user)

    query = db.query(Student)
    if search:
        query = query.filter(
            (Student.name.contains(search)) | (Student.student_id.contains(search))
        )
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if student_status:
        query = query.filter(Student.status == student_status)

    total = query.count()
    students = query.order_by(Student.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    items = [StudentResponse.model_validate(s).model_dump(mode="json") for s in students]
    return ApiResponse(data={"items": items, "total": total, "page": page, "per_page": per_page})


@router.post("/students", response_model=ApiResponse)
def api_create_student(
    body: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 创建学生
    '''
    _require_admin(current_user)

    existing = db.query(Student).filter(Student.student_id == body.student_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="学号已存在")

    if body.class_id:
        cls = db.query(Class).filter(Class.id == body.class_id).first()
        if cls is None:
            raise HTTPException(status_code=404, detail="班级不存在")

    student = Student(
        name=body.name,
        student_id=body.student_id,
        class_id=body.class_id,
        parent_name=body.parent_name,
        parent_phone=body.parent_phone,
    )
    db.add(student)

    # 更新班级学生计数
    if body.class_id:
        cls = db.query(Class).filter(Class.id == body.class_id).first()
        if cls:
            cls.student_count = db.query(Student).filter(Student.class_id == body.class_id).count() + 1

    _log_action(db, current_user, "新增学生", f"{body.name} ({body.student_id})")
    db.commit()
    db.refresh(student)

    return ApiResponse(message="学生已创建", data=StudentResponse.model_validate(student).model_dump(mode="json"))


@router.post("/students/{sid}/transfer", response_model=ApiResponse)
def api_transfer_student(
    sid: str,
    body: TransferRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 学生转班
    '''
    _require_admin(current_user)

    student = db.query(Student).filter(Student.id == sid).first()
    if student is None:
        raise HTTPException(status_code=404, detail="学生不存在")

    new_class = db.query(Class).filter(Class.id == body.new_class_id).first()
    if new_class is None:
        raise HTTPException(status_code=404, detail="目标班级不存在")

    old_class_id = student.class_id
    student.class_id = body.new_class_id

    # 更新班级学生计数
    if old_class_id:
        old_cls = db.query(Class).filter(Class.id == old_class_id).first()
        if old_cls:
            old_cls.student_count = max(0, old_cls.student_count - 1)
    new_class.student_count = new_class.student_count + 1

    _log_action(db, current_user, "学生转班", f"{student.name} → {new_class.name}")
    db.commit()

    return ApiResponse(message="转班成功", data=StudentResponse.model_validate(student).model_dump(mode="json"))


@router.post("/students/{sid}/toggle-ban", response_model=ApiResponse)
def api_toggle_ban_student(
    sid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 禁用/启用学生
    '''
    _require_admin(current_user)

    student = db.query(Student).filter(Student.id == sid).first()
    if student is None:
        raise HTTPException(status_code=404, detail="学生不存在")

    student.status = "banned" if student.status == "active" else "active"
    action = "禁用学生" if student.status == "banned" else "启用学生"
    _log_action(db, current_user, action, student.name)
    db.commit()

    return ApiResponse(
        message=f"学生已{'禁用' if student.status == 'banned' else '启用'}",
        data=StudentResponse.model_validate(student).model_dump(mode="json"),
    )


# ── 运动项目管理 ─────────────────────────────────────────────

@router.get("/exercise-types", response_model=ApiResponse)
def api_list_exercise_types(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 查询运动项目列表
    '''
    _require_admin(current_user)

    types = db.query(ExerciseType).order_by(ExerciseType.created_at).all()
    items = [ExerciseTypeResponse.model_validate(t).model_dump(mode="json") for t in types]
    return ApiResponse(data=items)


@router.post("/exercise-types", response_model=ApiResponse)
def api_create_exercise_type(
    body: ExerciseTypeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 创建运动项目
    '''
    _require_admin(current_user)

    existing = db.query(ExerciseType).filter(ExerciseType.name == body.name).first()
    if existing:
        raise HTTPException(status_code=409, detail="运动项目名称已存在")

    et = ExerciseType(name=body.name, unit=body.unit, description=body.description)
    db.add(et)
    _log_action(db, current_user, "新增运动项目", body.name)
    db.commit()
    db.refresh(et)

    return ApiResponse(message="运动项目已创建", data=ExerciseTypeResponse.model_validate(et).model_dump(mode="json"))


@router.put("/exercise-types/{et_id}", response_model=ApiResponse)
def api_update_exercise_type(
    et_id: str,
    body: ExerciseTypeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 更新运动项目（含启用/停用）
    '''
    _require_admin(current_user)

    et = db.query(ExerciseType).filter(ExerciseType.id == et_id).first()
    if et is None:
        raise HTTPException(status_code=404, detail="运动项目不存在")

    if body.name is not None:
        dup = db.query(ExerciseType).filter(ExerciseType.name == body.name, ExerciseType.id != et_id).first()
        if dup:
            raise HTTPException(status_code=409, detail="运动项目名称已存在")
        et.name = body.name
    if body.unit is not None:
        et.unit = body.unit
    if body.description is not None:
        et.description = body.description
    if body.status is not None:
        et.status = body.status

    _log_action(db, current_user, "更新运动项目", et.name)
    db.commit()

    return ApiResponse(message="运动项目已更新", data=ExerciseTypeResponse.model_validate(et).model_dump(mode="json"))


# ── 操作日志 ─────────────────────────────────────────────────

@router.get("/logs", response_model=ApiResponse)
def api_list_logs(
    action_type: Optional[str] = Query(None, description="操作类型筛选"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 分页查询管理操作日志
    '''
    _require_admin(current_user)

    query = db.query(AdminLog)
    if action_type:
        query = query.filter(AdminLog.action_type == action_type)

    total = query.count()
    logs = query.order_by(AdminLog.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

    from backend.admin.schemas import AdminLogResponse
    items = [AdminLogResponse.model_validate(log).model_dump(mode="json") for log in logs]
    return ApiResponse(data={"items": items, "total": total, "page": page, "per_page": per_page})
