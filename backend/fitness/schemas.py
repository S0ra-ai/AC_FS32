'''
:brief 健身模块 Pydantic 数据模型
:desc 定义运动训练会话的创建、查询、统计及排行榜响应模型。

:author AI
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ExerciseSessionCreate(BaseModel):
    '''
    :brief 创建运动训练会话请求体
    '''
    device_id: str
    user_id: Optional[str] = Field(None, description="用户 ID")
    class_name: Optional[str] = Field(None, description="班级名称")
    task_name: Optional[str] = Field(None, description="任务名称")
    exercise_type: str = Field(..., description="运动类型: situp, pushup, squat, plank")
    duration_sec: int = Field(0, ge=0, description="持续时间（秒）")
    rep_count: int = Field(0, ge=0, description="重复次数")
    avg_interval: float = Field(0.0, ge=0, description="平均间隔（秒）")
    direction: str = Field("unknown", description="检测方向")


class ExerciseSessionResponse(BaseModel):
    '''
    :brief 运动训练会话响应体
    '''
    id: int
    device_id: str
    user_id: Optional[str] = None
    class_name: Optional[str] = None
    task_name: Optional[str] = None
    exercise_type: str
    duration_sec: int
    rep_count: int
    avg_interval: float
    direction: str
    created_at: datetime

    class Config:
        from_attributes = True


class ExerciseStatsResponse(BaseModel):
    '''
    :brief 运动统计摘要
    '''
    device_id: str
    total_sessions: int = 0
    total_reps: int = 0
    total_duration_sec: int = 0
    best_count: int = 0
    avg_count: float = 0.0
    exercise_type: str = ""


class ExerciseQuery(BaseModel):
    '''
    :brief 运动数据查询参数
    '''
    device_id: str
    user_id: Optional[str] = None
    class_name: Optional[str] = None
    task_name: Optional[str] = None
    exercise_type: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: int = Field(50, ge=1, le=500)


class LeaderboardEntry(BaseModel):
    '''
    :brief 排行榜条目
    '''
    rank: int
    device_id: str
    username: Optional[str] = None
    class_name: Optional[str] = None
    best_count: int
    total_sessions: int
