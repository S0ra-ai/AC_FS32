"""
:brief 初始化模块统一入口
:desc 提供初始化器注册表、加载器协议和启动钩子管理

:author k1d
:date 2026/01/04
:version 1.0.0
:history
    1.0.0 - 2026/01/04
        :brief 初始版本
"""

from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from core.DataBuffer import DataBuffer
    from core.EventBus import EventBus
    from core.StateStore import StateStore

logger = logging.getLogger("core.init")


class InitCallable(Protocol):
    """
    :brief 初始化函数签名
    """

    def __call__(
        self,
        *,
        event_bus: Optional["EventBus"] = None,
        state_store: Optional["StateStore"] = None,
        data_buffer: Optional["DataBuffer"] = None,
        **kwargs: Any,
    ) -> None: ...


@dataclass
class InitSpec:
    """
    :brief 初始化任务定义
    """

    name: str
    callback: InitCallable
    order: int = 100


_INIT_REGISTRY: Dict[str, InitSpec] = {}


def register_initializer(name: str, callback: InitCallable, order: int = 100) -> None:
    """
    :brief 注册一个初始化函数
    """
    if name in _INIT_REGISTRY:
        logger.warning(f"Initializer '{name}' already registered. Overwriting.")

    _INIT_REGISTRY[name] = InitSpec(name=name, callback=callback, order=order)
    logger.debug(f"Registered initializer: {name} (order={order})")


def discover_initializers() -> None:
    """
    :brief 自动导入同目录下的初始化模块
    """
    root = Path(__file__).resolve().parent

    for py_file in sorted(root.glob("*.py")):
        if py_file.name in {"__init__.py"} or py_file.name.startswith("_"):
            continue

        module_name = f"{__package__}.{py_file.stem}" if __package__ else f"core.init.{py_file.stem}"
        try:
            importlib.import_module(module_name)
            logger.debug(f"Discovered initializer module: {module_name}")
        except Exception:
            logger.exception(f"Failed to import initializer module: {module_name}")


def initialize_all(
    *,
    event_bus: Optional["EventBus"] = None,
    state_store: Optional["StateStore"] = None,
    data_buffer: Optional["DataBuffer"] = None,
    **kwargs: Any,
) -> None:
    """
    :brief 依次执行已注册的初始化任务
    """
    discover_initializers()

    specs = sorted(_INIT_REGISTRY.values(), key=lambda s: s.order)
    logger.info(f"Running {len(specs)} initializer(s).")

    for spec in specs:
        try:
            logger.info(f"[Init] {spec.name} start.")
            spec.callback(
                event_bus=event_bus,
                state_store=state_store,
                data_buffer=data_buffer,
                **kwargs,
            )
            logger.info(f"[Init] {spec.name} done.")
        except Exception:
            logger.exception(f"Initializer '{spec.name}' failed.")

    logger.info("All initializers completed.")


__all__ = [
    "register_initializer",
    "initialize_all",
    "discover_initializers",
]
