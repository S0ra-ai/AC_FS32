'''
:brief 控制指令发送器
:desc 通过 MQTT 桥接向指定设备发送控制指令。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.mqtt_bridge.client import MqttBridge

logger = logging.getLogger(__name__)


def send_control_command(bridge: "MqttBridge", device_id: str, command: dict) -> bool:
    '''
    :brief 向设备发送控制指令
    :param bridge: MQTT 桥接实例
    :param device_id: 目标设备标识符
    :param command: 命令字典，格式 {"command": "move.forward", "action": "move.forward", "params": {...}}
    :return 发送成功返回 True
    '''
    topic = f"ac_fs32/{device_id}/control"
    ok = bridge.publish(topic, command, qos=1)

    if ok:
        logger.info(
            "[Control] 已发送指令 action=%s → %s",
            command.get("action", "?"), device_id,
        )
    else:
        logger.warning(
            "[Control] 指令发送失败 action=%s → %s",
            command.get("action", "?"), device_id,
        )

    return ok
