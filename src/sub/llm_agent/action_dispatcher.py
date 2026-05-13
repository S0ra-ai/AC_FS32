"""
:brief LLM 动作分发器
:desc 配置驱动的动作注册与分发。从 config/llm_agent.json 的 action_registry
      加载动作定义，动态导入事件类并发布事件。支持 function calling 格式和
      正则 fallback。支持前置条件检查与 ActionResultEvent 反馈。

:author AI
:date 2025/07/15
:version 2.1.0
:history
    2.1.0 - 2025/07/15
        :brief 新增前置条件检查与 ActionResultEvent 反馈
    2.0.0 - 2025/07/15
        :brief 重构为配置驱动，支持动态动作注册
    1.0.0 - 2026/03/18
        :brief 初始版本
"""

from __future__ import annotations

import importlib
import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from core.pub.event.ai import AgentActionEvent, ActionResultEvent
from core.pub.event.runtime import (
    RuntimeActionResultEvent,
    STATUS_ACCEPTED,
    STATUS_REJECTED,
)
from sub.logger import Logger

if TYPE_CHECKING:
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = Logger.get_logger("LLMAgent.ActionDispatcher")

# 通用正则
_PATTERN_FUNC_CALL = re.compile(r"(\w+)\((.*?)\)")
_PATTERN_RGB = re.compile(r"\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")


class ActionRegistry:
    """
    :brief 配置驱动的动作注册表
    :desc 从配置加载动作定义，提供动作描述列表（用于提示词注入）
    """

    def __init__(self, registry_config: Dict[str, Dict]):
        """
        :brief 初始化动作注册表
        :param registry_config: action_registry 配置段
        """
        self._actions: Dict[str, Dict] = registry_config
        self._event_cache: Dict[str, type] = {}

    def get_action(self, name: str) -> Optional[Dict]:
        """
        :brief 获取动作定义
        :param name: 动作名称
        :return: 动作配置或 None
        """
        return self._actions.get(name)

    def list_actions(self) -> List[str]:
        return list(self._actions.keys())

    def get_event_class(self, action_name: str) -> Optional[type]:
        """
        :brief 动态导入并缓存事件类
        :param action_name: 动作名称
        :return: 事件类或 None
        """
        if action_name in self._event_cache:
            return self._event_cache[action_name]

        action_def = self._actions.get(action_name)
        if not action_def:
            return None

        event_path = action_def.get("event_class", "")
        if not event_path:
            return None

        try:
            module_path, class_name = event_path.rsplit(".", 1)
        except ValueError:
            logger.error(f"[ActionRegistry] 事件类路径格式无效: {event_path}")
            return None

        try:
            module = importlib.import_module(module_path)
            cls = getattr(module, class_name)
            self._event_cache[action_name] = cls
            return cls
        except ModuleNotFoundError:
            logger.error(f"[ActionRegistry] 模块未找到: {module_path}")
            return None
        except AttributeError:
            logger.error(f"[ActionRegistry] 模块 {module_path} 中未找到类 {class_name}")
            return None
        except Exception as e:
            logger.error(f"[ActionRegistry] 导入事件类失败 {event_path}: {e}")
            return None

    def build_action_prompt(self) -> str:
        """
        :brief 生成动作库描述文本（注入系统提示词）
        :return: 动作库 Markdown 列表
        """
        lines = []
        for name, action_def in self._actions.items():
            desc = action_def.get("description", name)
            examples = action_def.get("examples", [])
            if examples:
                example_str = examples[0]
                lines.append(f"- {desc}：{example_str}")
            else:
                lines.append(f"- {desc}：{name}")
        return "\n".join(lines)


class ActionDispatcher:
    """
    :brief LLM 动作分发器
    :desc 配置驱动的动作解析与事件分发
    """

    def __init__(
        self,
        event_bus: "EventBus",
        action_registry: ActionRegistry,
        source: str = "llm_agent",
        state_store: Optional["StateStore"] = None,
    ):
        """
        :brief 初始化动作分发器
        :param event_bus: 事件总线实例
        :param action_registry: 动作注册表
        :param source: 事件来源标识
        :param state_store: 状态存储实例（用于前置条件检查）
        """
        self._event_bus = event_bus
        self._registry = action_registry
        self._source = source
        self._state_store = state_store

    def dispatch(self, actions: List[str]) -> List[bool]:
        """
        :brief 批量分发动作
        :param actions: 动作字符串列表
        :return: 每个动作的执行结果列表
        """
        results = []
        for action in actions:
            success = self._dispatch_single(action)
            results.append(success)
        return results

    def _dispatch_single(self, action: str) -> bool:
        """
        :brief 分发单个动作
        :desc 优先尝试配置驱动匹配，失败则用 RGB 正则 fallback。
              分发前检查前置条件，分发后发布 ActionResultEvent。
        :param action: 动作字符串
        :return: True 表示成功分发
        """
        action = action.strip()
        if not action:
            return False

        try:
            # 1. 尝试 function call 解析: func_name('arg1', ...)
            func_name, args = self.parse_function_call(action)
            if func_name:
                action_def = self._registry.get_action(func_name)
                if action_def:
                    # 前置条件检查
                    ok, msg = self._check_preconditions(func_name, action_def)
                    if not ok:
                        logger.warning(f"[ActionDispatcher] 前置条件不满足 '{func_name}': {msg}")
                        self._publish_action_result(func_name, False, msg, status=STATUS_REJECTED)
                        return False
                    result = self._dispatch_by_config(func_name, action_def, args)
                    self._publish_action_result(
                        func_name, result, "动作已分发，等待执行结果" if result else "动作分发失败"
                    )
                    return result

            # 2. 简单关键词匹配（action 本身就是动作名）
            action_lower = action.lower().strip()
            action_def = self._registry.get_action(action_lower)
            if action_def:
                ok, msg = self._check_preconditions(action_lower, action_def)
                if not ok:
                    logger.warning(f"[ActionDispatcher] 前置条件不满足 '{action_lower}': {msg}")
                    self._publish_action_result(action_lower, False, msg, status=STATUS_REJECTED)
                    return False
                result = self._dispatch_by_config(action_lower, action_def, [])
                self._publish_action_result(
                    action_lower, result, "动作已分发，等待执行结果" if result else "动作分发失败"
                )
                return result

            # 3. RGB 正则 fallback: (R, G, B)
            rgb_match = _PATTERN_RGB.search(action)
            if rgb_match:
                r = max(0, min(255, int(rgb_match.group(1))))
                g = max(0, min(255, int(rgb_match.group(2))))
                b = max(0, min(255, int(rgb_match.group(3))))
                rgb_def = self._registry.get_action("rgb_control")
                if rgb_def:
                    result = self._dispatch_by_config("rgb_control", rgb_def, [], {"colors": [(0, r, g, b)]})
                    self._publish_action_result("rgb_control", result, "灯光设置成功" if result else "灯光设置失败")
                    return result

            logger.warning(f"[ActionDispatcher] 未识别的动作: {action}")
            self._event_bus.publish(
                AgentActionEvent(
                    source=self._source,
                    action_type="unknown",
                    action_params={"raw": action},
                )
            )
            self._publish_action_result("unknown", False, f"未识别的动作: {action}", status=STATUS_REJECTED)
            return False

        except Exception as e:
            logger.error(f"[ActionDispatcher] 分发动作失败 '{action}': {e}")
            self._publish_action_result(action, False, str(e), status=STATUS_REJECTED)
            return False

    def _dispatch_by_config(
        self,
        action_name: str,
        action_def: Dict,
        args: List[str],
        override_params: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        :brief 根据配置定义分发动作
        :param action_name: 动作名称
        :param action_def: 动作配置
        :param args: 解析出的函数参数列表
        :param override_params: 覆盖参数（如 RGB 值直接传入）
        :return: True 表示成功
        """
        event_cls = self._registry.get_event_class(action_name)
        if event_cls is None:
            logger.warning(f"[ActionDispatcher] 动作 '{action_name}' 无对应事件类")
            return False

        # 构建事件参数
        params_def = action_def.get("params", {})
        event_kwargs: Dict[str, Any] = {"source": self._source}

        if override_params:
            event_kwargs.update(override_params)
        else:
            # 按配置中参数定义的顺序，映射 args 到参数名
            param_names = list(params_def.keys())
            for i, param_name in enumerate(param_names):
                param_spec = params_def[param_name]
                if i < len(args):
                    event_kwargs[param_name] = self._cast_param(args[i], param_spec)
                elif "default" in param_spec:
                    event_kwargs[param_name] = param_spec["default"]

        try:
            event = event_cls(**event_kwargs)
            self._event_bus.publish(event)

            self._event_bus.publish(
                AgentActionEvent(
                    source=self._source,
                    action_type=action_name,
                    action_params={k: v for k, v in event_kwargs.items() if k != "source"},
                )
            )

            logger.info(f"[ActionDispatcher] 分发动作: {action_name} params={event_kwargs}")
            return True

        except Exception as e:
            logger.error(f"[ActionDispatcher] 创建事件失败 {action_name}: {e}")
            return False

    def _check_preconditions(self, action_name: str, action_def: Dict) -> tuple:
        """
        :brief 检查动作前置条件
        :param action_name: 动作名称
        :param action_def: 动作配置（可含 preconditions 字段）
        :return: (ok: bool, message: str)
        """
        preconditions = action_def.get("preconditions")
        if not preconditions or not self._state_store:
            return (True, "")

        checks = preconditions.get("checks", [])
        for check in checks:
            state_key = check.get("state_key", "")
            expected = check.get("expected")
            message = check.get("message", f"前置条件不满足: {state_key}")

            if not state_key:
                continue

            actual = self._state_store.get(state_key)
            if actual != expected:
                return (False, message)

        return (True, "")

    def _publish_action_result(
        self,
        action_type: str,
        success: bool,
        message: str,
        status: str = "",
    ) -> None:
        """
        :brief 发布动作分发结果事件
        :param action_type: 动作类型
        :param success: 是否成功分发
        :param message: 结果描述
        """
        runtime_status = status or (STATUS_ACCEPTED if success else STATUS_REJECTED)
        try:
            self._event_bus.publish(
                ActionResultEvent(
                    source=self._source,
                    action_type=action_type,
                    success=success,
                    message=message,
                )
            )
            self._event_bus.publish(
                RuntimeActionResultEvent(
                    source=self._source,
                    domain="llm_agent",
                    op=action_type,
                    status=runtime_status,
                    message=message,
                )
            )
        except Exception as e:
            logger.error(f"[ActionDispatcher] 发布动作结果事件失败: {e}")

    @staticmethod
    def _cast_param(value: str, param_spec: Dict) -> Any:
        """
        :brief 根据参数类型定义转换值
        """
        param_type = param_spec.get("type", "string")
        try:
            if param_type == "int":
                return int(value)
            elif param_type == "float":
                return float(value)
            elif param_type == "bool":
                return value.lower() in ("true", "1", "yes")
            else:
                return value
        except (ValueError, AttributeError):
            logger.warning(f"[ActionDispatcher] 参数类型转换失败: {value} -> {param_type}, 使用默认值")
            return param_spec.get("default", value)

    @staticmethod
    def parse_function_call(action: str) -> Tuple[str, List[str]]:
        """
        :brief 解析函数调用字符串
        :param action: 如 "func_name('arg1', 'arg2')"
        :return: (函数名, [参数列表])
        """
        match = _PATTERN_FUNC_CALL.match(action.strip())
        if not match:
            return ("", [])
        func_name = match.group(1)
        args_str = match.group(2)
        args = [a.strip().strip("'\"") for a in args_str.split(",") if a.strip()]
        return (func_name, args)


__all__ = ["ActionDispatcher", "ActionRegistry"]
