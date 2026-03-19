"""
设备管理API - 多设备绑定、状态监控
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from typing import Optional, List
import logging

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, not_found, server_error, forbidden
from service.device_manager import device_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/device", tags=["设备管理"])

# ========== 请求模型 ==========

class DeviceRegisterRequest(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    device_type: Optional[str] = "puppy"
    firmware: Optional[str] = None

class DeviceBindRequest(BaseModel):
    device_id: str
    relation_type: Optional[str] = "owner"

class DeviceUnbindRequest(BaseModel):
    device_id: str

class DeviceStatusUpdateRequest(BaseModel):
    device_id: str
    status: str  # online/offline
    battery: Optional[int] = None
    ip: Optional[str] = None
    firmware: Optional[str] = None

class DeviceShareRequest(BaseModel):
    device_id: str
    share_with_id: str
    share_type: str = "temporary"  # temporary/permanent
    expire_hours: int = 24
    permissions: List[str] = ["view", "control"]

# ========== 设备注册 ==========

@router.post("/register")
async def register_device(
    request: DeviceRegisterRequest,
    current_user: dict = Depends(get_current_teacher)
):
    """注册新设备"""
    try:
        success = device_manager.register_device(
            device_id=request.device_id,
            device_name=request.device_name,
            device_type=request.device_type,
            firmware=request.firmware
        )
        
        if success:
            return success(message="设备注册成功")
        else:
            return server_error(message="设备注册失败")
    except Exception as e:
        logger.error(f"设备注册失败: {e}")
        return server_error(message=str(e))

# ========== 设备绑定 ==========

@router.post("/bind")
async def bind_device(
    request: DeviceBindRequest,
    current_user: dict = Depends(get_current_user)
):
    """绑定设备到当前用户"""
    try:
        user_id = current_user.get("user_id")
        success = device_manager.bind_device(
            device_id=request.device_id,
            user_id=user_id,
            relation_type=request.relation_type
        )
        
        if success:
            return success(message="设备绑定成功")
        else:
            return server_error(message="设备绑定失败")
    except Exception as e:
        logger.error(f"设备绑定失败: {e}")
        return server_error(message=str(e))

@router.post("/unbind")
async def unbind_device(
    request: DeviceUnbindRequest,
    current_user: dict = Depends(get_current_user)
):
    """解绑设备"""
    try:
        user_id = current_user.get("user_id")
        success = device_manager.unbind_device(
            device_id=request.device_id,
            user_id=user_id
        )
        
        if success:
            return success(message="设备解绑成功")
        else:
            return server_error(message="设备解绑失败")
    except Exception as e:
        logger.error(f"设备解绑失败: {e}")
        return server_error(message=str(e))

# ========== 设备查询 ==========

@router.get("/my-devices")
async def get_my_devices(
    current_user: dict = Depends(get_current_user)
):
    """获取当前用户绑定的所有设备"""
    try:
        user_id = current_user.get("user_id")
        devices = device_manager.get_user_devices(user_id)
        return success(data={
            "total": len(devices),
            "devices": devices
        })
    except Exception as e:
        logger.error(f"获取设备列表失败: {e}")
        return server_error(message=str(e))

@router.get("/{device_id}/users")
async def get_device_users(
    device_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """获取设备绑定的所有用户"""
    try:
        users = device_manager.get_device_users(device_id)
        return success(data={
            "device_id": device_id,
            "total": len(users),
            "users": users
        })
    except Exception as e:
        logger.error(f"获取设备用户失败: {e}")
        return server_error(message=str(e))

# ========== 设备状态 ==========

@router.post("/status")
async def update_device_status(
    request: DeviceStatusUpdateRequest,
    current_user: dict = Depends(get_current_user)
):
    """更新设备状态（通常由设备自己上报）"""
    try:
        success = device_manager.update_device_status(
            device_id=request.device_id,
            status={
                "status": request.status,
                "battery": request.battery,
                "ip": request.ip,
                "firmware": request.firmware
            }
        )
        
        if success:
            return success(message="状态更新成功")
        else:
            return server_error(message="状态更新失败")
    except Exception as e:
        logger.error(f"状态更新失败: {e}")
        return server_error(message=str(e))

@router.get("/online")
async def get_online_devices(
    current_user: dict = Depends(get_current_admin)
):
    """获取所有在线设备"""
    try:
        devices = device_manager.get_online_devices()
        return success(data={
            "total": len(devices),
            "devices": devices
        })
    except Exception as e:
        logger.error(f"获取在线设备失败: {e}")
        return server_error(message=str(e))

# ========== 设备分享 ==========

@router.post("/share")
async def share_device(
    request: DeviceShareRequest,
    current_user: dict = Depends(get_current_teacher)
):
    """分享设备给其他用户"""
    try:
        owner_id = current_user.get("user_id")
        success = device_manager.share_device(
            device_id=request.device_id,
            owner_id=owner_id,
            share_with_id=request.share_with_id,
            share_type=request.share_type,
            expire_hours=request.expire_hours,
            permissions=request.permissions
        )
        
        if success:
            return success(message="设备分享成功")
        else:
            return server_error(message="设备分享失败")
    except Exception as e:
        logger.error(f"设备分享失败: {e}")
        return server_error(message=str(e))

# ========== 设备日志 ==========

@router.get("/{device_id}/logs")
async def get_device_logs(
    device_id: str,
    limit: int = Query(100, ge=1, le=500),
    current_user: dict = Depends(get_current_admin)
):
    """获取设备操作日志"""
    try:
        logs = device_manager.get_device_logs(device_id, limit)
        return success(data={
            "device_id": device_id,
            "total": len(logs),
            "logs": logs
        })
    except Exception as e:
        logger.error(f"获取设备日志失败: {e}")
        return server_error(message=str(e))
