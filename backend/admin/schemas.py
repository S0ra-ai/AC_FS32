'''
:brief 管理后台 Pydantic 数据模型
:desc 定义管理后台各接口的请求/响应模型。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ── 用户管理 ─────────────────────────────────────────────────

class UserListItem(BaseModel):
    '''
    :brief 用户列表条目
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    role: str
    is_active: bool
    created_at: datetime


class UserUpdateRequest(BaseModel):
    '''
    :brief 用户更新请求体
    '''
    role: Optional[str] = Field(None, pattern=r"^(admin|operator|viewer|teacher)$")
    is_active: Optional[bool] = None


# ── 教师管理 ─────────────────────────────────────────────────

class TeacherCreate(BaseModel):
    '''
    :brief 创建教师请求体
    '''
    name: str = Field(..., min_length=1, max_length=64)
    employee_id: str = Field(..., min_length=1, max_length=32)
    phone: Optional[str] = Field(None, max_length=20)
    username: Optional[str] = Field(None, min_length=2, max_length=64, description="同时创建登录账户")
    password: Optional[str] = Field(None, min_length=6, description="登录密码（创建账户时必填）")


class TeacherUpdate(BaseModel):
    '''
    :brief 更新教师请求体
    '''
    name: Optional[str] = Field(None, max_length=64)
    phone: Optional[str] = Field(None, max_length=20)
    status: Optional[str] = Field(None, pattern=r"^(active|inactive)$")


class TeacherResponse(BaseModel):
    '''
    :brief 教师响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str] = None
    name: str
    employee_id: str
    phone: Optional[str] = None
    status: str
    created_at: datetime


# ── 班级管理 ─────────────────────────────────────────────────

class ClassCreate(BaseModel):
    '''
    :brief 创建班级请求体
    '''
    name: str = Field(..., min_length=1, max_length=64)
    grade: int = Field(default=1, ge=1, le=6)
    head_teacher_id: Optional[str] = None


class ClassUpdate(BaseModel):
    '''
    :brief 更新班级请求体
    '''
    name: Optional[str] = Field(None, max_length=64)
    grade: Optional[int] = Field(None, ge=1, le=6)


class ClassResponse(BaseModel):
    '''
    :brief 班级响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    grade: int
    head_teacher_id: Optional[str] = None
    student_count: int
    created_at: datetime


class BindTeacherRequest(BaseModel):
    '''
    :brief 绑定班主任请求体
    '''
    teacher_id: str


# ── 学生管理 ─────────────────────────────────────────────────

class StudentCreate(BaseModel):
    '''
    :brief 创建学生请求体
    '''
    name: str = Field(..., min_length=1, max_length=64)
    student_id: str = Field(..., min_length=1, max_length=32)
    class_id: Optional[str] = None
    parent_name: Optional[str] = Field(None, max_length=64)
    parent_phone: Optional[str] = Field(None, max_length=20)


class StudentResponse(BaseModel):
    '''
    :brief 学生响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: Optional[str] = None
    name: str
    student_id: str
    class_id: Optional[str] = None
    parent_name: Optional[str] = None
    parent_phone: Optional[str] = None
    status: str
    last_active: Optional[datetime] = None
    created_at: datetime


class TransferRequest(BaseModel):
    '''
    :brief 学生转班请求体
    '''
    new_class_id: str


# ── 运动项目 ─────────────────────────────────────────────────

class ExerciseTypeCreate(BaseModel):
    '''
    :brief 创建运动项目请求体
    '''
    name: str = Field(..., min_length=1, max_length=64)
    unit: str = Field(default="个", max_length=16)
    description: Optional[str] = None


class ExerciseTypeUpdate(BaseModel):
    '''
    :brief 更新运动项目请求体
    '''
    name: Optional[str] = Field(None, max_length=64)
    unit: Optional[str] = Field(None, max_length=16)
    description: Optional[str] = None
    status: Optional[str] = Field(None, pattern=r"^(active|inactive)$")


class ExerciseTypeResponse(BaseModel):
    '''
    :brief 运动项目响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    unit: str
    description: Optional[str] = None
    status: str
    created_at: datetime


# ── 操作日志 ─────────────────────────────────────────────────

class AdminLogResponse(BaseModel):
    '''
    :brief 管理操作日志响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: int
    operator_id: str
    operator_name: str
    action_type: str
    target: str
    detail: Optional[str] = None
    created_at: datetime


# ── 仪表盘 ───────────────────────────────────────────────────

class DashboardStats(BaseModel):
    '''
    :brief 仪表盘统计数据
    '''
    student_count: int = 0
    active_student_count: int = 0
    teacher_count: int = 0
    class_count: int = 0
    checkin_trend: list = Field(default_factory=list)
