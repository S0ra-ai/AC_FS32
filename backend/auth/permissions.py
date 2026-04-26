'''
:brief 设备级 RBAC 权限检查
:desc 提供 check_device_access 依赖函数，控制用户对设备资源的访问权限。
     admin 角色可访问所有设备；operator/viewer 只能访问 own/shared 设备。

:author AC_FS32
:date 2025/07/10
:version 1.0.0
:history
    1.0.0 - 2025/07/10
        :brief 初始创建
'''

import json
import logging
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.database.models import Device, User

logger = logging.getLogger(__name__)

# 角色等级定义：数值越大权限越高
_ROLE_HIERARCHY = {
    "viewer": 0,
    "operator": 1,
    "admin": 2,
}


def check_device_access(
    user: User,
    device_id: str,
    db: Session,
    required_role: str = "operator",
) -> Device:
    '''
    :brief 检查用户是否有权访问指定设备
    :desc
        - admin 可访问所有设备
        - operator/viewer 只能访问自己拥有的或被共享的设备
    :param user: 当前认证用户
    :param device_id: 目标设备标识符
    :param db: 数据库会话
    :param required_role: 最低要求角色（operator 或 viewer）
    :return Device ORM 对象
    :raises HTTPException: 设备不存在返回 404，权限不足返回 403
    '''
    device = db.query(Device).filter(Device.device_id == device_id).first()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"设备不存在: {device_id}",
        )

    # admin 可访问所有设备
    if user.role == "admin":
        return device

    # 检查角色等级是否满足要求
    user_level = _ROLE_HIERARCHY.get(user.role, -1)
    required_level = _ROLE_HIERARCHY.get(required_role, 1)
    if user_level < required_level:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"角色 {user.role} 权限不足，需要 {required_role} 或更高",
        )

    # 检查设备所有权
    if device.owner_id == user.id:
        return device

    # 检查共享列表
    shared_ids = _parse_shared_with(device.shared_with_json)
    if user.id in shared_ids:
        return device

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"无权访问设备: {device_id}",
    )


def _parse_shared_with(shared_with_json: Optional[str]) -> list:
    '''
    :brief 解析设备共享用户 JSON 数组
    :param shared_with_json: JSON 字符串或 None
    :return 用户 ID 列表
    '''
    if not shared_with_json:
        return []
    try:
        result = json.loads(shared_with_json)
        if isinstance(result, list):
            return result
    except (json.JSONDecodeError, TypeError):
        logger.warning("[RBAC] shared_with_json 解析失败: %s", shared_with_json)
    return []
