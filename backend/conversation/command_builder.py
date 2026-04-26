'''
:brief 命令构建与执行器
:desc 将 CommandAction 转换为 MQTT 命令并发送到设备

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import logging
import uuid
from typing import Any, Protocol

from backend.shared_action_registry import normalize_action_name

from .schemas import CommandAction

logger = logging.getLogger(__name__)


class MqttBridgeProtocol(Protocol):
    '''MQTT 桥接接口协议（供类型检查使用）'''

    async def publish(self, topic: str, payload: dict) -> None: ...


# 动作名到 MQTT 命令字的映射
_ACTION_CMD_MAP: dict[str, str] = {
    "move.stop": "stop",
    "move.forward": "move",
    "move.backward": "move",
    "move.turn_left": "move",
    "move.turn_right": "move",
    "peripheral.led": "set_led",
    "peripheral.buzzer": "play_sound",
    "mapping.start": "start_mapping",
    "mapping.stop": "stop_mapping",
    "calibration.imu": "calibrate",
    "move": "move",
    "stop": "stop",
    "set_led": "set_led",
    "play_sound": "play_sound",
    "start_mapping": "start_mapping",
    "stop_mapping": "stop_mapping",
    "calibrate_servo": "calibrate_servo",
    "get_status": "get_status",
    "get_battery": "get_battery",
    "patrol": "patrol",
    "follow_line": "follow_line",
    "start_situp": "start_situp",
    "stop_exercise": "stop_exercise",
    "query_exercise": "query_exercise",
}


class ConversationCommandBuilder:
    '''将对话产生的动作列表转换为设备命令并执行'''

    async def execute_actions(
        self,
        actions: list[CommandAction],
        mqtt_bridge: Any,
    ) -> list[CommandAction]:
        '''
        :brief 逐个执行动作：构建 MQTT 命令 → 发送 → 更新状态
        :param actions: 待执行的动作列表
        :param mqtt_bridge: MQTT 桥接实例（需实现 publish 方法）
        :return: 状态已更新的动作列表
        '''
        results: list[CommandAction] = []

        for action in actions:
            normalized_action = normalize_action_name(action.action)
            cmd_name = _ACTION_CMD_MAP.get(normalized_action)
            if cmd_name is None:
                logger.warning("[CmdBuilder] 未知动作: %s", normalized_action)
                results.append(action.model_copy(update={
                    "action": normalized_action,
                    "status": "rejected",
                    "result_message": "unsupported_action",
                }))
                continue

            topic = f"ac_fs32/control/{action.device_id}/command"
            command_id = action.command_id or uuid.uuid4().hex
            payload = {
                "cmd": cmd_name,
                "params": action.params,
                "op": normalized_action,
                "command_id": command_id,
            }

            try:
                await mqtt_bridge.publish(topic, payload)
                logger.info(
                    "[CmdBuilder] 已发送命令 %s → %s", cmd_name, action.device_id
                )
                results.append(action.model_copy(update={
                    "action": normalized_action,
                    "status": "accepted",
                    "command_id": command_id,
                    "result_message": "mqtt_publish_accepted",
                }))
            except Exception as e:
                logger.error(
                    "[CmdBuilder] 发送命令失败 %s: %s", cmd_name, e
                )
                results.append(action.model_copy(update={
                    "action": normalized_action,
                    "status": "failed",
                    "command_id": command_id,
                    "result_message": str(e),
                }))

        return results
