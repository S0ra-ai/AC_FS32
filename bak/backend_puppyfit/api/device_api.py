"""
设备管理API - 多设备绑定、状态监控、按用户查询设备
修复500错误和字段持久化问题，统一使用 online_status
"""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from typing import Optional, List
import logging
import sqlite3
from datetime import datetime, timedelta

from utils.auth import get_current_user, get_current_teacher, get_current_admin
from utils.response import success, not_found, server_error, forbidden
from service.device_manager import device_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/device", tags=["设备管理"])

# ========== 请求模型 ==========

class DeviceRegisterRequest(BaseModel):
    """设备注册请求 - 支持完整信息"""
    device_id: str
    device_name: Optional[str] = None
    device_type: Optional[str] = "puppy"
    firmware_version: Optional[str] = None
    battery: Optional[int] = 100
    ip: Optional[str] = None
    status: Optional[str] = "offline"  # 初始状态

class DeviceBindRequest(BaseModel):
    """设备绑定请求"""
    device_id: str
    relation_type: Optional[str] = "owner"

class DeviceUnbindRequest(BaseModel):
    """设备解绑请求"""
    device_id: str

class DeviceStatusUpdateRequest(BaseModel):
    """设备状态更新请求 - 支持完整信息"""
    device_id: str
    status: str  # online/offline
    battery: Optional[int] = None
    ip: Optional[str] = None
    firmware_version: Optional[str] = None

class DeviceShareRequest(BaseModel):
    """设备分享请求"""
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
    """注册新设备 - 修复500错误和字段持久化"""
    try:
        logger.info(f"设备注册请求: {request.device_id}, 用户: {current_user.get('user_id')}")
        logger.info(f"注册数据: device_name={request.device_name}, firmware={request.firmware_version}, battery={request.battery}, ip={request.ip}")
        
        result = device_manager.register_device(
            device_id=request.device_id,
            device_name=request.device_name,
            device_type=request.device_type,
            firmware_version=request.firmware_version,
            battery=request.battery,
            ip=request.ip,
            status=request.status
        )
        
        if result is True:
            # 注册成功后立即查询设备信息返回
            device_info = device_manager.get_device_by_id(request.device_id)
            if device_info:
                logger.info(f"设备注册成功: {request.device_id}, 返回信息: {device_info}")
                return success(data=device_info, message="设备注册成功")
            else:
                return success(message="设备注册成功", data={"device_id": request.device_id})
        else:
            logger.error(f"设备注册失败: {request.device_id}")
            return server_error(message="设备注册失败")
            
    except Exception as e:
        logger.error(f"设备注册异常: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

# ========== 设备绑定 ==========

@router.post("/bind")
async def bind_device(
    request: DeviceBindRequest,
    current_user: dict = Depends(get_current_user)
):
    """绑定设备到当前用户 - 修复500错误"""
    try:
        user_id = current_user.get("user_id")
        user_name = current_user.get("name", "用户")
        
        logger.info(f"设备绑定请求: {request.device_id} -> 用户 {user_id}({user_name})")
        
        result = device_manager.bind_device(
            device_id=request.device_id,
            user_id=user_id,
            relation_type=request.relation_type
        )
        
        if result is True:
            # 绑定成功后返回设备信息
            device_info = device_manager.get_device_by_id(request.device_id)
            logger.info(f"设备绑定成功: {request.device_id} -> {user_id}")
            if device_info:
                return success(data=device_info, message="设备绑定成功")
            else:
                return success(message="设备绑定成功", data={"device_id": request.device_id})
        elif result is False:
            logger.error(f"设备绑定失败: {request.device_id} -> {user_id}")
            return server_error(message="设备绑定失败")
        else:
            logger.warning(f"设备绑定返回非布尔值: {result}, 类型: {type(result)}")
            return success(data=result, message="设备绑定成功")
            
    except Exception as e:
        logger.error(f"设备绑定异常: {e}")
        import traceback
        traceback.print_exc()
        return server_error(message=str(e))

@router.post("/unbind")
async def unbind_device(
    request: DeviceUnbindRequest,
    current_user: dict = Depends(get_current_user)
):
    """解绑设备"""
    try:
        user_id = current_user.get("user_id")
        logger.info(f"设备解绑请求: {request.device_id} -> 用户 {user_id}")
        
        result = device_manager.unbind_device(
            device_id=request.device_id,
            user_id=user_id
        )
        
        if result is True:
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
        logger.info(f"查询用户 {user_id} 的设备列表")
        
        devices = device_manager.get_user_devices(user_id)
        
        return success(data={
            "total": len(devices),
            "devices": devices
        })
    except Exception as e:
        logger.error(f"获取设备列表失败: {e}")
        return server_error(message=str(e))

@router.get("/by-user")
async def get_devices_by_user(
    user_id: str = Query(..., description="用户ID"),
    current_user: dict = Depends(get_current_teacher)
):
    """获取指定用户绑定的设备列表（教师端用）"""
    try:
        logger.info(f"教师查询用户 {user_id} 的设备列表")
        
        # 验证学生存在
        conn = sqlite3.connect('puppy.db')
        cursor = conn.cursor()
        cursor.execute("SELECT real_name FROM users WHERE user_id = ? AND role='student'", (user_id,))
        student = cursor.fetchone()
        conn.close()
        
        if not student:
            return not_found(message="学生不存在")
        
        devices = device_manager.get_user_devices(user_id)
        
        return success(data={
            "user_id": user_id,
            "user_name": student[0] or "未知",
            "total": len(devices),
            "devices": devices
        })
    except Exception as e:
        logger.error(f"获取用户设备失败: {e}")
        return server_error(message=str(e))

@router.get("/{device_id}/users")
async def get_device_users(
    device_id: str,
    current_user: dict = Depends(get_current_teacher)
):
    """获取设备绑定的所有用户"""
    try:
        logger.info(f"查询设备 {device_id} 的绑定用户")
        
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
    """更新设备状态 - 支持固件版本、电量、IP"""
    try:
        logger.info(f"设备状态更新: {request.device_id} -> {request.status}")
        
        result = device_manager.update_device_status(
            device_id=request.device_id,
            status={
                "status": request.status,
                "battery": request.battery,
                "ip": request.ip,
                "firmware_version": request.firmware_version
            }
        )
        
        if result is True:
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
        logger.info(f"设备分享: {request.device_id} 从 {owner_id} 到 {request.share_with_id}")
        
        result = device_manager.share_device(
            device_id=request.device_id,
            owner_id=owner_id,
            share_with_id=request.share_with_id,
            share_type=request.share_type,
            expire_hours=request.expire_hours,
            permissions=request.permissions
        )
        
        if result is True:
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

# ========== 获取单个设备详情 ==========

@router.get("/{device_id}")
async def get_device_detail(
    device_id: str,
    current_user: dict = Depends(get_current_user)
):
    """获取设备详细信息"""
    try:
        device = device_manager.get_device_by_id(device_id)
        if not device:
            return not_found(message="设备不存在")
        
        # 获取设备绑定的用户
        users = device_manager.get_device_users(device_id)
        device["bound_users"] = users
        device["bound_count"] = len(users)
        
        return success(data=device)
    except Exception as e:
        logger.error(f"获取设备详情失败: {e}")
        return server_error(message=str(e))

# ========== 获取所有设备（管理员） ==========

@router.get("/all")
async def get_all_devices(
    limit: int = Query(100, ge=1, le=1000),
    current_user: dict = Depends(get_current_admin)
):
    """获取所有设备列表（管理员）"""
    try:
        devices = device_manager.get_all_devices(limit)
        return success(data={
            "total": len(devices),
            "devices": devices
        })
    except Exception as e:
        logger.error(f"获取所有设备失败: {e}")
        return server_error(message=str(e))

# ========== 转移设备所有权 ==========

@router.post("/transfer")
async def transfer_device(
    device_id: str = Query(..., description="设备ID"),
    to_user_id: str = Query(..., description="目标用户ID"),
    current_user: dict = Depends(get_current_admin)
):
    """转移设备所有权（管理员）"""
    try:
        from_user_id = current_user.get("user_id")
        logger.info(f"转移设备所有权: {device_id} 从 {from_user_id} 到 {to_user_id}")
        
        result = device_manager.transfer_ownership(
            device_id=device_id,
            from_user_id=from_user_id,
            to_user_id=to_user_id
        )
        
        if result is True:
            return success(message="设备所有权转移成功")
        else:
            return server_error(message="设备所有权转移失败")
    except Exception as e:
        logger.error(f"转移所有权失败: {e}")
        return server_error(message=str(e))
