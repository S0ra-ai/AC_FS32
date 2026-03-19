'''
:brief 设备管理器
:desc 提供设备注册、心跳更新、在线检测等业务逻辑封装。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief Initial creation
'''

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from backend.database.models import Device

logger = logging.getLogger(__name__)

_HEARTBEAT_TIMEOUT_SECONDS = 60


class DeviceManager:
    '''
    :brief 设备管理器
    :desc 封装设备 CRUD 与在线状态判定逻辑，通过依赖注入获取数据库会话。
    '''

    def __init__(self, db: Session):
        self._db = db

    def register_device(
        self, device_id: str, name: str, platform_type: int
    ) -> Device:
        '''
        :brief 注册新设备
        :param device_id: 设备唯一标识符
        :param name: 设备名称
        :param platform_type: 平台类型 (1=小车, 2=小狗)
        :return 已创建的 Device ORM 对象
        '''
        device = Device(
            device_id=device_id,
            name=name,
            platform_type=platform_type,
            is_online=False,
        )
        self._db.add(device)
        self._db.commit()
        self._db.refresh(device)
        logger.info("[Device] 设备注册成功: %s (%s)", device_id, name)
        return device

    def update_heartbeat(self, device_id: str) -> None:
        '''
        :brief 更新设备心跳时间并标记为在线
        :param device_id: 设备唯一标识符
        '''
        device = self.get_device(device_id)
        if device is None:
            return
        device.last_heartbeat = datetime.now(timezone.utc)
        device.is_online = True
        self._db.commit()

    def get_device(self, device_id: str) -> Optional[Device]:
        '''
        :brief 按 device_id 查询设备
        :param device_id: 设备唯一标识符
        :return Device 或 None
        '''
        return (
            self._db.query(Device)
            .filter(Device.device_id == device_id)
            .first()
        )

    def list_devices(self) -> list[Device]:
        '''
        :brief 获取全部设备列表
        :return 设备列表
        '''
        return self._db.query(Device).all()

    def is_online(self, device_id: str) -> bool:
        '''
        :brief 判断设备是否在线（心跳在 60 秒内）
        :param device_id: 设备唯一标识符
        :return 是否在线
        '''
        device = self.get_device(device_id)
        if device is None or device.last_heartbeat is None:
            return False
        cutoff = datetime.now(timezone.utc) - timedelta(
            seconds=_HEARTBEAT_TIMEOUT_SECONDS
        )
        return device.last_heartbeat >= cutoff

    def remove_device(self, device_id: str) -> None:
        '''
        :brief 删除设备
        :param device_id: 设备唯一标识符
        '''
        device = self.get_device(device_id)
        if device is None:
            return
        self._db.delete(device)
        self._db.commit()
        logger.info("[Device] 设备已删除: %s", device_id)

    def update_device(
        self,
        device_id: str,
        name: Optional[str] = None,
        config_json: Optional[dict] = None,
    ) -> Optional[Device]:
        '''
        :brief 更新设备信息
        :param device_id: 设备唯一标识符
        :param name: 新名称（可选）
        :param config_json: 新配置（可选）
        :return 更新后的 Device 或 None
        '''
        device = self.get_device(device_id)
        if device is None:
            return None
        if name is not None:
            device.name = name
        if config_json is not None:
            device.config_json = json.dumps(config_json, ensure_ascii=False)
        self._db.commit()
        self._db.refresh(device)
        return device
