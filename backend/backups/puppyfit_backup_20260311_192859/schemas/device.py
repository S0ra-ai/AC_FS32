from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class DeviceBase(BaseModel):
    device_id: str
    device_name: str
    usrid: str
    ip: Optional[str] = None

class DeviceCreate(DeviceBase):
    """设备绑定时的输入"""
    pass

class DeviceHeartbeat(BaseModel):
    """心跳上报格式（对应文档中的设备基础信息）"""
    device_id: str
    device_name: str
    usrid: str
    timestamp: int  # UTC Unix epoch
    status: str  # online/offline
    firmware_version: str
    ip: str
    battery: int
    free_space: Optional[int] = None

class DeviceResponse(DeviceBase):
    """设备信息返回"""
    firmware_version: Optional[str] = None
    battery: int
    status: str
    last_heartbeat: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True