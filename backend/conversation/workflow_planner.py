'''
:brief 工作流规划器
:desc 利用 LLM 函数调用能力，将用户自然语言指令解析为结构化机器人动作

:author AC_FS32
:date 2026/03/19
:version 1.0.0
:history
    1.0.0 - 2026/03/19
        :brief 初始版本
'''

import json
import logging
from typing import Optional

from .llm_client import LlmClient
from .schemas import CommandAction

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是 AC_FS32 机器人控制助手。你的职责是理解用户意图，与用户自然对话，并在需要时控制机器人执行动作。

## 平台类型
- type 1: 小车（Ackermann 底盘，四轮差速）
- type 2: 小狗（四足机器人）

## 行为准则
1. 当用户进行日常对话（闲聊、提问）时，直接用自然语言回复，不调用任何工具。
2. 当用户发出控制指令（如"前进""停下""开灯"）时，调用对应的工具函数，并用简短的自然语言确认。
3. 若指令参数不明确，先询问用户，不要猜测危险参数（如高速运动）。
4. 始终使用中文回复。

## 可用动作一览
- move: 控制移动（linear_speed, angular_speed, duration_s）
- stop: 立即停止
- set_led: 控制 LED（on: bool, r, g, b）
- play_sound: 播放提示音（frequency_hz, duration_s）
- start_mapping: 开始建图
- stop_mapping: 停止建图
- calibrate_servo: 校准舵机（servo_id, position）
- get_status: 获取设备状态
- get_battery: 查询电池电量
- patrol: 自动巡逻（route_id）
- follow_line: 循线行驶（speed）
- start_situp: 开始仰卧起坐训练（duration_sec）
- stop_exercise: 停止当前运动训练
- query_exercise: 查询运动训练记录和历史成绩
"""

# 机器人可执行动作的完整定义
AVAILABLE_ACTIONS: list[dict] = [
    {
        "name": "move",
        "description": "控制机器人移动。linear_speed 为线速度 (m/s, -1.0~1.0)，angular_speed 为角速度 (rad/s)，duration_s 为持续时间（秒）。",
        "parameters": {
            "linear_speed": {"type": "number", "description": "线速度 m/s，正值前进，负值后退"},
            "angular_speed": {"type": "number", "description": "角速度 rad/s，正值左转，负值右转"},
            "duration_s": {"type": "number", "description": "持续时间（秒），0 表示持续运动直到 stop"},
        },
    },
    {
        "name": "stop",
        "description": "立即停止机器人所有运动",
        "parameters": {},
    },
    {
        "name": "set_led",
        "description": "控制 LED 灯",
        "parameters": {
            "on": {"type": "boolean", "description": "开启或关闭"},
            "r": {"type": "integer", "description": "红色通道 0-255"},
            "g": {"type": "integer", "description": "绿色通道 0-255"},
            "b": {"type": "integer", "description": "蓝色通道 0-255"},
        },
    },
    {
        "name": "play_sound",
        "description": "播放蜂鸣器提示音",
        "parameters": {
            "frequency_hz": {"type": "integer", "description": "频率 Hz"},
            "duration_s": {"type": "number", "description": "持续时间（秒）"},
        },
    },
    {
        "name": "start_mapping",
        "description": "开始 SLAM 建图",
        "parameters": {},
    },
    {
        "name": "stop_mapping",
        "description": "停止建图并保存地图",
        "parameters": {},
    },
    {
        "name": "calibrate_servo",
        "description": "校准指定舵机到目标位置",
        "parameters": {
            "servo_id": {"type": "integer", "description": "舵机 ID"},
            "position": {"type": "integer", "description": "目标位置 (500-2500)"},
        },
    },
    {
        "name": "get_status",
        "description": "获取机器人当前状态信息",
        "parameters": {},
    },
    {
        "name": "get_battery",
        "description": "查询电池电量（毫伏）",
        "parameters": {},
    },
    {
        "name": "patrol",
        "description": "按指定路线自动巡逻",
        "parameters": {
            "route_id": {"type": "string", "description": "巡逻路线 ID"},
        },
    },
    {
        "name": "follow_line",
        "description": "循线行驶",
        "parameters": {
            "speed": {"type": "number", "description": "行驶速度 m/s"},
        },
    },
    {
        "name": "start_situp",
        "description": "开始仰卧起坐训练",
        "parameters": {
            "duration_sec": {"type": "integer", "description": "计时时长（秒），默认60"},
        },
    },
    {
        "name": "stop_exercise",
        "description": "停止当前运动训练",
        "parameters": {},
    },
    {
        "name": "query_exercise",
        "description": "查询运动训练记录和历史成绩",
        "parameters": {},
    },
]


class WorkflowPlanner:
    '''基于 LLM 的工作流规划器'''

    def __init__(self, llm_client: LlmClient):
        '''
        :brief 初始化规划器
        :param llm_client: LLM 客户端实例
        '''
        self.llm_client = llm_client
        self._tools_schema = self._build_tools_schema()

    @staticmethod
    def _build_tools_schema() -> list[dict]:
        '''
        :brief 将 AVAILABLE_ACTIONS 转换为 OpenAI tools 格式
        :return: OpenAI function calling 工具定义列表
        '''
        tools = []
        for action in AVAILABLE_ACTIONS:
            properties = {}
            required = []
            for param_name, param_info in action["parameters"].items():
                properties[param_name] = {
                    "type": param_info["type"],
                    "description": param_info["description"],
                }
                required.append(param_name)

            tools.append({
                "type": "function",
                "function": {
                    "name": action["name"],
                    "description": action["description"],
                    "parameters": {
                        "type": "object",
                        "properties": properties,
                        "required": required,
                    },
                },
            })
        return tools

    async def plan(
        self,
        user_message: str,
        context: Optional[list[dict]] = None,
    ) -> tuple[str, list[CommandAction]]:
        '''
        :brief 解析用户意图并生成动作列表
        :param user_message: 用户消息
        :param context: 对话上下文（消息历史）
        :return: (LLM 回复文本, 动作列表)
        '''
        messages = list(context) if context else []
        messages.append({"role": "user", "content": user_message})

        choice = await self.llm_client.chat(
            messages=messages,
            system_prompt=SYSTEM_PROMPT,
            tools=self._tools_schema,
        )

        reply_text = choice.get("content") or ""
        actions: list[CommandAction] = []

        tool_calls = choice.get("tool_calls")
        if tool_calls:
            for tc in tool_calls:
                func = tc.get("function", {})
                func_name = func.get("name", "")
                try:
                    func_args = json.loads(func.get("arguments", "{}"))
                except json.JSONDecodeError:
                    func_args = {}

                actions.append(CommandAction(
                    device_id="",  # 由 engine 填充
                    action=func_name,
                    params=func_args,
                    status="pending",
                ))

            if not reply_text:
                action_names = ", ".join(a.action for a in actions)
                reply_text = f"好的，正在执行：{action_names}"

        return reply_text, actions
