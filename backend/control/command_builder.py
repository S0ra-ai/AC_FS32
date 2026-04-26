'''
:brief 控制命令构建器
:desc 提供各类设备控制指令的构建方法，输出标准化的 MQTT 命令字典。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from __future__ import annotations

import uuid


class CommandBuilder:
    '''
    :brief 设备控制指令构建器
    :desc 将高层操作转换为统一的 MQTT 命令格式:
          {"command": str, "action": str, "op": str, "params": dict, "command_id": str}
    '''

    @staticmethod
    def _make(action: str, params: dict | None = None) -> dict:
        '''
        :brief 构造通用命令字典
        :param action: 动作名称
        :param params: 动作参数
        :return 标准命令字典
        '''
        return {
            "command": action,
            "action": action,
            "op": action,
            "params": params or {},
            "command_id": uuid.uuid4().hex[:12],
        }

    @staticmethod
    def build_move_command(linear: float, angular: float) -> dict:
        '''
        :brief 构建运动指令
        :param linear: 线速度 (m/s)
        :param angular: 角速度 (rad/s)
        :return 命令字典
        '''
        return CommandBuilder._make("move", {
            "linear_speed": linear,
            "angular_speed": angular,
        })

    @staticmethod
    def build_stop_command() -> dict:
        '''
        :brief 构建紧急停止指令
        :return 命令字典
        '''
        return CommandBuilder._make("stop")

    @staticmethod
    def build_led_command(r: int, g: int, b: int) -> dict:
        '''
        :brief 构建 LED 设置指令
        :param r: 红色通道 (0-255)
        :param g: 绿色通道 (0-255)
        :param b: 蓝色通道 (0-255)
        :return 命令字典
        '''
        return CommandBuilder._make("set_led", {"r": r, "g": g, "b": b})

    @staticmethod
    def build_mapping_command(action: str) -> dict:
        '''
        :brief 构建建图控制指令
        :param action: "start" 或 "stop"
        :return 命令字典
        '''
        cmd_action = "start_mapping" if action == "start" else "stop_mapping"
        return CommandBuilder._make(cmd_action)

    @staticmethod
    def build_calibrate_command(calibration_type: str) -> dict:
        '''
        :brief 构建校准指令
        :param calibration_type: 校准类型，如 "imu", "servo"
        :return 命令字典
        '''
        return CommandBuilder._make("calibrate", {"type": calibration_type})
