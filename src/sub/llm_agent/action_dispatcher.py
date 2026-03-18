'''
:brief LLM 动作分发器
:desc 解析 LLM 返回的动作字符串，映射为系统事件并发布

:author AI
:date 2026/03/18
:version 1.0.0
:history
    1.0.0 - 2026/03/18
        :brief 初始版本
'''
from __future__ import annotations

import re
import logging
from typing import TYPE_CHECKING, List, Optional, Tuple

from core.pub.event.vision import TrackingStartEvent, TrackingStopEvent
from core.pub.event.ai import AgentActionEvent
from core.pub.event.behavior import FollowStartEvent, FollowStopEvent
from sub.controller.events import ChassisMoveEvent, ChassisStopEvent, RGBEvent

if TYPE_CHECKING:
    from core.EventBus import EventBus

logger = logging.getLogger(__name__)

# 动作函数名正则
_PATTERN_TRACKING = re.compile(r"object_tracking\(['\"]?(.*?)['\"]?\)")
_PATTERN_FOLLOWING = re.compile(r"line_following\(['\"]?(.*?)['\"]?\)")
_PATTERN_FOLLOW_PERSON = re.compile(r"follow_person\((.*?)\)")
_PATTERN_RGB = re.compile(r"\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")
_PATTERN_FUNC_CALL = re.compile(r"(\w+)\((.*?)\)")


class ActionDispatcher:
    '''
    :brief LLM 动作分发器
    :desc 将 LLM 输出的动作字符串解析并映射为事件总线事件
    '''

    def __init__(self, event_bus: "EventBus", source: str = "llm_agent"):
        '''
        :brief 初始化动作分发器
        :param event_bus: 事件总线实例
        :param source: 事件来源标识
        '''
        self._event_bus = event_bus
        self._source = source

    def dispatch(self, actions: List[str]) -> List[bool]:
        '''
        :brief 批量分发动作
        :param actions: 动作字符串列表
        :return: 每个动作的执行结果列表
        '''
        results = []
        for action in actions:
            success = self._dispatch_single(action)
            results.append(success)
        return results

    def _dispatch_single(self, action: str) -> bool:
        '''
        :brief 分发单个动作
        :param action: 动作字符串，如 "object_tracking('red')" 或 "(255,0,0)"
        :return: True 表示成功分发
        '''
        action = action.strip()
        if not action:
            return False

        try:
            # 颜色追踪: object_tracking('red')
            match = _PATTERN_TRACKING.search(action)
            if match:
                color = match.group(1)
                return self._dispatch_object_tracking(color)

            # 巡线: line_following('black')
            match = _PATTERN_FOLLOWING.search(action)
            if match:
                color = match.group(1)
                return self._dispatch_line_following(color)

            # 人员跟随: follow_person()
            match = _PATTERN_FOLLOW_PERSON.search(action)
            if match:
                return self._dispatch_follow_person()

            # RGB 灯: (255, 0, 0)
            match = _PATTERN_RGB.search(action)
            if match:
                r, g, b = int(match.group(1)), int(match.group(2)), int(match.group(3))
                return self._dispatch_rgb(r, g, b)

            # 简单命令关键词
            action_lower = action.lower()
            if action_lower == "stop":
                return self._dispatch_stop()
            if action_lower == "forward":
                return self._dispatch_move(linear_speed=0.2)
            if action_lower == "backward":
                return self._dispatch_move(linear_speed=-0.2)
            if action_lower == "turn_left":
                return self._dispatch_move(angular_speed=-0.5)
            if action_lower == "turn_right":
                return self._dispatch_move(angular_speed=0.5)
            if action_lower == "stop_tracking":
                return self._dispatch_stop_tracking()
            if action_lower == "stop_follow":
                return self._dispatch_stop_follow()

            logger.warning(f"[ActionDispatcher] 未识别的动作: {action}")
            self._event_bus.publish(AgentActionEvent(
                source=self._source,
                action_type="unknown",
                action_params={"raw": action},
            ))
            return False

        except Exception as e:
            logger.error(f"[ActionDispatcher] 分发动作失败 '{action}': {e}")
            return False

    # ============ 动作处理 ============

    def _dispatch_object_tracking(self, color: str) -> bool:
        '''
        :brief 分发颜色追踪动作
        :param color: 目标颜色名称
        '''
        logger.info(f"[ActionDispatcher] 启动颜色追踪: {color}")
        self._event_bus.publish(TrackingStartEvent(
            source=self._source,
            target_type="color",
            target_value=color,
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="object_tracking",
            action_params={"color": color},
        ))
        return True

    def _dispatch_line_following(self, color: str) -> bool:
        '''
        :brief 分发巡线动作
        :param color: 线条颜色
        '''
        logger.info(f"[ActionDispatcher] 启动巡线: {color}")
        self._event_bus.publish(TrackingStartEvent(
            source=self._source,
            target_type="line",
            target_value=color,
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="line_following",
            action_params={"color": color},
        ))
        return True

    def _dispatch_rgb(self, r: int, g: int, b: int) -> bool:
        '''
        :brief 分发 RGB 灯控制动作
        :param r: 红色分量 0-255
        :param g: 绿色分量 0-255
        :param b: 蓝色分量 0-255
        '''
        logger.info(f"[ActionDispatcher] 设置 RGB: ({r}, {g}, {b})")
        self._event_bus.publish(RGBEvent(
            source=self._source,
            colors=[(0, r, g, b)],
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="rgb_control",
            action_params={"r": r, "g": g, "b": b},
        ))
        return True

    def _dispatch_stop(self) -> bool:
        '''
        :brief 分发停止底盘动作
        '''
        logger.info("[ActionDispatcher] 停止底盘")
        self._event_bus.publish(ChassisStopEvent(source=self._source))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="stop",
        ))
        return True

    def _dispatch_move(
        self,
        linear_speed: float = 0.0,
        angular_speed: float = 0.0,
    ) -> bool:
        '''
        :brief 分发底盘移动动作
        :param linear_speed: 线速度 m/s
        :param angular_speed: 角速度 rad/s
        '''
        logger.info(
            f"[ActionDispatcher] 移动 linear={linear_speed} angular={angular_speed}"
        )
        self._event_bus.publish(ChassisMoveEvent(
            source=self._source,
            linear_speed=linear_speed,
            angular_speed=angular_speed,
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="move",
            action_params={
                "linear_speed": linear_speed,
                "angular_speed": angular_speed,
            },
        ))
        return True

    def _dispatch_follow_person(self) -> bool:
        '''
        :brief 分发人员跟随动作
        '''
        logger.info("[ActionDispatcher] 启动人员跟随")
        self._event_bus.publish(FollowStartEvent(
            source=self._source,
            target_type="person",
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="follow_person",
        ))
        return True

    def _dispatch_stop_follow(self) -> bool:
        '''
        :brief 分发停止跟随动作
        '''
        logger.info("[ActionDispatcher] 停止跟随")
        self._event_bus.publish(FollowStopEvent(
            source=self._source,
            reason="user_command",
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="stop_follow",
        ))
        return True

    def _dispatch_stop_tracking(self) -> bool:
        '''
        :brief 分发停止追踪动作
        '''
        logger.info("[ActionDispatcher] 停止追踪")
        self._event_bus.publish(TrackingStopEvent(
            source=self._source,
            target_type="color",
        ))
        self._event_bus.publish(AgentActionEvent(
            source=self._source,
            action_type="stop_tracking",
        ))
        return True

    @staticmethod
    def parse_function_call(action: str) -> Tuple[str, List[str]]:
        '''
        :brief 解析函数调用字符串
        :param action: 如 "func_name('arg1', 'arg2')"
        :return: (函数名, [参数列表])
        '''
        match = _PATTERN_FUNC_CALL.match(action.strip())
        if not match:
            return ("", [])
        func_name = match.group(1)
        args_str = match.group(2)
        args = [
            a.strip().strip("'\"")
            for a in args_str.split(",")
            if a.strip()
        ]
        return (func_name, args)


__all__ = ["ActionDispatcher"]
