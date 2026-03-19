'''
:brief 控制模块请求 / 响应模型
:desc 定义设备控制指令的 Pydantic 模型。

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

from typing import Dict

from pydantic import BaseModel, Field


class ControlCommand(BaseModel):
    '''
    :brief 控制指令请求体
    :desc 支持的 action 值:
          - move: params {linear_speed, angular_speed}
          - stop: 无参数
          - set_led: params {color, mode} 或 {r, g, b}
          - play_sound: params {text}
          - start_mapping / stop_mapping: 无参数
          - calibrate: params {type}
    '''
    action: str = Field(..., description="指令动作名称")
    params: Dict = Field(default_factory=dict, description="动作参数")


class ControlResponse(BaseModel):
    '''
    :brief 控制指令响应体
    '''
    success: bool = True
    message: str = ""
    command_id: str = ""
