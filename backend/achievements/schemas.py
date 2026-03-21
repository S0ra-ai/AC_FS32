'''
:brief 成就系统 Pydantic 数据模型
:desc 定义成就列表、检查等接口的请求/响应模型。

:author AI Assistant
:date 2026/03/21
:version 1.0.0
:history
    1.0.0 - 2026/03/21
        :brief Initial creation
'''

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class AchievementResponse(BaseModel):
    '''
    :brief 已获得成就响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    title: str
    description: Optional[str] = None
    icon: str
    earned_at: datetime


class AchievementAvailable(BaseModel):
    '''
    :brief 可获得成就（含解锁状态）
    '''
    type: str
    title: str
    description: str
    icon: str
    unlocked: bool = False
    earned_at: Optional[datetime] = None
