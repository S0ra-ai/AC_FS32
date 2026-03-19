from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime
import logging

from data_model.models import Device
from schemas.device import DeviceCreate, DeviceHeartbeat

logger = logging.getLogger(__name__)

class DeviceService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def bind_device(self, device_data: DeviceCreate) -> Device:
        """绑定新设备"""
        # 检查是否已存在
        stmt = select(Device).where(Device.device_id == device_data.device_id)
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if existing:
            # 更新绑定关系
            existing.usrid = device_data.usrid
            existing.device_name = device_data.device_name
            existing.ip = device_data.ip
            await self.db.commit()
            await self.db.refresh(existing)
            logger.info(f"Device {device_data.device_id} rebound to user {device_data.usrid}")
            return existing
        else:
            # 创建新设备
            new_device = Device(
                device_id=device_data.device_id,
                device_name=device_data.device_name,
                usrid=device_data.usrid,
                ip=device_data.ip,
                status="offline",
                battery=100
            )
            self.db.add(new_device)
            await self.db.commit()
            await self.db.refresh(new_device)
            logger.info(f"New device {device_data.device_id} bound to user {device_data.usrid}")
            return new_device
    
    async def update_heartbeat(self, heartbeat: DeviceHeartbeat):
        """更新心跳"""
        stmt = (
            update(Device)
            .where(Device.device_id == heartbeat.device_id)
            .where(Device.usrid == heartbeat.usrid)
            .values(
                status=heartbeat.status,
                firmware_version=heartbeat.firmware_version,
                ip=heartbeat.ip,
                battery=heartbeat.battery,
                last_heartbeat=datetime.fromtimestamp(heartbeat.timestamp)
            )
        )
        result = await self.db.execute(stmt)
        await self.db.commit()
        
        if result.rowcount == 0:
            logger.warning(f"Heartbeat from unbound device: {heartbeat.device_id}")
    
    async def get_device(self, device_id: str) -> Device:
        """获取设备信息"""
        stmt = select(Device).where(Device.device_id == device_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_user_devices(self, usrid: str) -> list[Device]:
        """获取用户的所有设备"""
        stmt = select(Device).where(Device.usrid == usrid)
        result = await self.db.execute(stmt)
        return result.scalars().all()