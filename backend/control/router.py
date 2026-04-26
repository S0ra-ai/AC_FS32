'''
:brief 控制模块路由
:desc 提供设备指令下发和紧急停止 REST API 端点。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.auth.jwt_handler import get_current_user
from backend.auth.permissions import check_device_access
from backend.control.command_builder import CommandBuilder
from backend.control.schemas import ControlCommand, ControlResponse
from backend.database.models import Device, User
from backend.database.session import get_db
from backend.mqtt_bridge.handlers.control import send_control_command
from backend.schemas.common import ApiResponse
from backend.shared_action_registry import get_action, normalize_action_name, public_actions, registry_version

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/actions", response_model=ApiResponse)
async def list_actions(_current_user: User = Depends(get_current_user)):
    '''
    :brief 返回共享 Action Registry 的后端可见动作目录
    '''
    return ApiResponse(
        success=True,
        message="ok",
        data={
            "registry_version": registry_version(),
            "actions": public_actions(),
        },
    )


def _get_bridge():
    '''
    :brief 延迟导入获取 MQTT 桥接单例
    :return MqttBridge 实例
    '''
    from backend.mqtt_bridge.client import mqtt_bridge
    return mqtt_bridge


def _get_online_device(device_id: str, db: Session) -> Device:
    '''
    :brief 查询设备并校验在线状态
    :param device_id: 设备标识符
    :param db: 数据库会话
    :return Device ORM 对象
    :raises HTTPException: 设备不存在或离线时抛出
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"设备不存在: {device_id}",
        )
    if not device.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"设备离线: {device_id}",
        )
    return device


@router.post("/{device_id}/command", response_model=ApiResponse)
async def send_command(
    device_id: str,
    cmd: ControlCommand,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 向设备发送控制指令
    :param device_id: 目标设备标识符
    :param cmd: 控制指令
    :param db: 数据库会话
    :param current_user: 当前已认证用户
    :return 统一 API 响应
    '''
    device = check_device_access(current_user, device_id, db, required_role="operator")
    if not device.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"设备离线: {device_id}",
        )
    normalized_action = normalize_action_name(cmd.action)
    action_def = get_action(normalized_action)
    if action_def is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的指令: {cmd.action}",
        )

    # 通过 CommandBuilder 构建标准命令
    builder_map = {
        "move.stop": lambda _: CommandBuilder.build_stop_command(),
        "move.forward": lambda p: CommandBuilder._make("move.forward", p),
        "move.backward": lambda p: CommandBuilder._make("move.backward", p),
        "move.turn_left": lambda p: CommandBuilder._make("move.turn_left", p),
        "move.turn_right": lambda p: CommandBuilder._make("move.turn_right", p),
        "peripheral.led": lambda p: CommandBuilder._make("peripheral.led", p),
        "peripheral.rgb": lambda p: CommandBuilder._make("peripheral.rgb", p),
        "peripheral.buzzer": lambda p: CommandBuilder._make("peripheral.buzzer", p),
        "mapping.start": lambda _: CommandBuilder._make("mapping.start"),
        "mapping.stop": lambda _: CommandBuilder._make("mapping.stop"),
        "calibration.imu": lambda p: CommandBuilder._make("calibration.imu", p),
        "move": lambda p: CommandBuilder.build_move_command(
            p.get("linear_speed", 0.0), p.get("angular_speed", 0.0),
        ),
        "stop": lambda _: CommandBuilder.build_stop_command(),
        "set_led": lambda p: CommandBuilder.build_led_command(
            p.get("r", 0), p.get("g", 0), p.get("b", 0),
        ),
        "play_sound": lambda p: CommandBuilder._make("play_sound", {"text": p.get("text", "")}),
        "start_mapping": lambda _: CommandBuilder.build_mapping_command("start"),
        "stop_mapping": lambda _: CommandBuilder.build_mapping_command("stop"),
        "calibrate": lambda p: CommandBuilder.build_calibrate_command(p.get("type", "imu")),
    }

    build_fn = builder_map.get(normalized_action)
    if build_fn is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的指令: {normalized_action}",
        )

    command = build_fn(cmd.params)
    bridge = _get_bridge()
    ok = send_control_command(bridge, device_id, command)

    if not ok:
        return ApiResponse(
            success=False,
            message="指令发送失败，设备可能未连接 MQTT",
            data=ControlResponse(
                success=False,
                message="MQTT 发送失败",
                command_id=command.get("command_id", ""),
            ).model_dump(),
        )

    logger.info(
        "[Control] user=%s action=%s registry_version=%s → device=%s",
        current_user.username, normalized_action, registry_version(), device_id,
    )

    return ApiResponse(
        success=True,
        message="指令已发送",
        data=ControlResponse(
            success=True,
            message="指令已发送",
            command_id=command.get("command_id", ""),
        ).model_dump(),
    )


@router.post("/{device_id}/stop", response_model=ApiResponse)
async def emergency_stop(
    device_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    '''
    :brief 紧急停止快捷接口
    :param device_id: 目标设备标识符
    :param db: 数据库会话
    :param current_user: 当前已认证用户
    :return 统一 API 响应
    '''
    device = check_device_access(current_user, device_id, db, required_role="operator")
    if not device.is_online:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"设备离线: {device_id}",
        )

    command = CommandBuilder.build_stop_command()
    bridge = _get_bridge()
    ok = send_control_command(bridge, device_id, command)

    if not ok:
        return ApiResponse(
            success=False,
            message="紧急停止发送失败",
            data=ControlResponse(
                success=False,
                message="MQTT 发送失败",
                command_id=command.get("command_id", ""),
            ).model_dump(),
        )

    logger.warning(
        "[Control] EMERGENCY STOP user=%s → device=%s",
        current_user.username, device_id,
    )

    return ApiResponse(
        success=True,
        message="紧急停止已发送",
        data=ControlResponse(
            success=True,
            message="紧急停止已发送",
            command_id=command.get("command_id", ""),
        ).model_dump(),
    )
