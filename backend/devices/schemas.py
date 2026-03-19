'''
:brief 设备模块 Pydantic 数据模型
:desc 定义设备注册、详情、更新等请求/响应模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class DeviceRegister(BaseModel):
    '''
    :brief 设备注册请求体
    '''
    device_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    platform_type: int = Field(..., ge=1, le=2, description="1=小车, 2=小狗")


class DeviceInfo(BaseModel):
    '''
    :brief 设备信息响应体
    '''
    model_config = ConfigDict(from_attributes=True)

    id: str
    device_id: str
    name: str
    platform_type: int
    is_online: bool
    last_heartbeat: Optional[datetime] = None


class DeviceUpdate(BaseModel):
    '''
    :brief 设备更新请求体
    '''
    name: Optional[str] = Field(default=None, max_length=128)
    config_json: Optional[dict] = None
