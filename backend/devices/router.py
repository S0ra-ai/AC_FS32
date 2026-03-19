'''
:brief 设备路由
:desc 提供设备注册、查询、更新、删除及状态查询接口。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.database.models import Device, TelemetryRecord, User
from backend.database.session import get_db
from backend.devices.manager import DeviceManager
from backend.devices.schemas import DeviceInfo, DeviceRegister, DeviceUpdate
from backend.schemas.common import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_manager(db: Session = Depends(get_db)) -> DeviceManager:
    '''
    :brief FastAPI 依赖：创建 DeviceManager 实例
    '''
    return DeviceManager(db)


@router.get("/", response_model=ApiResponse)
async def list_devices(
    _current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
):
    '''
    :brief 获取全部设备列表
    :return 设备列表
    '''
    devices = mgr.list_devices()
    items = [DeviceInfo.model_validate(d).model_dump(mode="json") for d in devices]
    return ApiResponse(success=True, data=items)


@router.get("/{device_id}", response_model=ApiResponse)
async def get_device(
    device_id: str,
    _current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
):
    '''
    :brief 获取指定设备详情
    :param device_id: 设备唯一标识符
    :return 设备信息
    '''
    device = mgr.get_device(device_id)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在",
        )
    info = DeviceInfo.model_validate(device)
    return ApiResponse(success=True, data=info.model_dump(mode="json"))


@router.post("/register", response_model=ApiResponse)
async def register_device(
    req: DeviceRegister,
    _current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
):
    '''
    :brief 注册新设备
    :param req: 设备注册请求体
    :return 已注册的设备信息
    '''
    existing = mgr.get_device(req.device_id)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="设备 ID 已存在",
        )

    device = mgr.register_device(req.device_id, req.name, req.platform_type)
    info = DeviceInfo.model_validate(device)
    return ApiResponse(success=True, message="设备注册成功", data=info.model_dump(mode="json"))


@router.put("/{device_id}", response_model=ApiResponse)
async def update_device(
    device_id: str,
    req: DeviceUpdate,
    _current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
):
    '''
    :brief 更新设备信息
    :param device_id: 设备唯一标识符
    :param req: 设备更新请求体
    :return 更新后的设备信息
    '''
    device = mgr.update_device(device_id, name=req.name, config_json=req.config_json)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在",
        )
    info = DeviceInfo.model_validate(device)
    return ApiResponse(success=True, message="设备信息已更新", data=info.model_dump(mode="json"))


@router.delete("/{device_id}", response_model=ApiResponse)
async def remove_device(
    device_id: str,
    current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
):
    '''
    :brief 删除设备（仅管理员）
    :param device_id: 设备唯一标识符
    :return 操作结果
    '''
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅管理员可删除设备",
        )

    device = mgr.get_device(device_id)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在",
        )

    mgr.remove_device(device_id)
    return ApiResponse(success=True, message="设备已删除")


@router.get("/{device_id}/status", response_model=ApiResponse)
async def get_device_status(
    device_id: str,
    _current_user: User = Depends(get_current_user),
    mgr: DeviceManager = Depends(_get_manager),
    db: Session = Depends(get_db),
):
    '''
    :brief 获取设备最新遥测数据
    :param device_id: 设备唯一标识符
    :return 在线状态与最近一条遥测记录
    '''
    device = mgr.get_device(device_id)
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="设备不存在",
        )

    online = mgr.is_online(device_id)

    # 查询最近一条遥测记录
    latest_telemetry = (
        db.query(TelemetryRecord)
        .filter(TelemetryRecord.device_id == device.id)
        .order_by(TelemetryRecord.timestamp.desc())
        .first()
    )

    telemetry_data = None
    if latest_telemetry is not None:
        telemetry_data = {
            "timestamp": latest_telemetry.timestamp.isoformat(),
            "battery_mv": latest_telemetry.battery_mv,
            "cpu_temp": latest_telemetry.cpu_temp,
            "imu_data": latest_telemetry.imu_data,
            "extras": latest_telemetry.extras,
        }

    return ApiResponse(
        success=True,
        data={
            "device_id": device_id,
            "is_online": online,
            "last_heartbeat": (
                device.last_heartbeat.isoformat() if device.last_heartbeat else None
            ),
            "telemetry": telemetry_data,
        },
    )
