'''
:brief 分析模块 Pydantic 模型
:desc 定义遥测查询参数与摘要响应模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TelemetryQuery(BaseModel):
    '''
    :brief 遥测数据查询参数
    '''
    device_id: str
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    limit: int = Field(default=100, ge=1, le=1000)


class TelemetrySummary(BaseModel):
    '''
    :brief 设备遥测摘要
    '''
    device_id: str
    avg_battery: float = Field(description="平均电池电压 (mV)")
    min_battery: float = Field(description="最低电池电压 (mV)")
    record_count: int = Field(description="遥测记录总数")
    online_duration_s: float = Field(description="在线时长 (秒)")
