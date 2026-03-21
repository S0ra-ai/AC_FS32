'''
:brief 教师端 Pydantic 数据模型
:desc 定义教师端各接口的请求/响应模型。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TaskCreate(BaseModel):
    '''
    :brief 创建任务请求体
    '''
    title: str = Field(..., min_length=1, max_length=128)
    student_id: Optional[str] = None
    device_id: Optional[str] = None
    exercise_type: str = Field(..., max_length=32)
    target_count: int = Field(..., ge=1)
    unit: str = Field(default="个", max_length=16)
    weight: float = Field(default=1.0, ge=0.0)
    deadline: Optional[datetime] = None


class TaskResponse(BaseModel):
    '''
    :brief 任务响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    teacher_id: str
    student_id: Optional[str] = None
    device_id: Optional[str] = None
    exercise_type: str
    target_count: int
    unit: str
    weight: float
    deadline: Optional[datetime] = None
    status: str
    created_at: datetime


class StudentBrief(BaseModel):
    '''
    :brief 学生简要信息
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    student_id: str
    class_id: Optional[str] = None
    status: str


class ClassStats(BaseModel):
    '''
    :brief 班级统计数据
    '''
    class_id: str
    class_name: str
    student_count: int = 0
    task_count: int = 0
    completed_task_count: int = 0
