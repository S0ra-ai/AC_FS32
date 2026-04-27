'''
:brief 子模块软件看门狗服务
:desc
    监控已注册组件的心跳时间戳；组件超过配置超时时间未上报心跳时，
    发布 FatalSubsystemErrorEvent 交给 MainController 既有致命错误/重启链路处理。

:author k1d
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief RES-02 子模块 Liveness Heartbeat + Watchdog
'''
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

from core.EventBus import EventBus
from core.pub.event.errors import FatalSubsystemErrorEvent


logger = logging.getLogger(__name__)


@dataclass
class WatchdogComponent:
    '''
    :brief 被监控组件状态
    '''
    name: str
    timeout_seconds: float
    heartbeat_interval_seconds: float
    last_heartbeat_monotonic: float
    last_heartbeat_ts: float
    missed: bool = False


class WatchdogService:
    '''
    :brief 软件 liveness 看门狗
    :desc
        线程安全注册组件并接收 heartbeat；后台监控线程周期扫描，
        发现超时后发布 FatalSubsystemErrorEvent。每次超时只发布一次，
        直到组件重新注册或收到新 heartbeat。
    '''

    DEFAULT_HEARTBEAT_INTERVAL_SECONDS = 5.0
    DEFAULT_TIMEOUT_SECONDS = 15.0
    DEFAULT_CHECK_INTERVAL_SECONDS = 1.0

    def __init__(
        self,
        event_bus: EventBus,
        *,
        enabled: bool = True,
        heartbeat_interval_seconds: float = DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        check_interval_seconds: float = DEFAULT_CHECK_INTERVAL_SECONDS,
    ):
        '''
        :brief 构造软件看门狗服务
        :param event_bus: 事件总线，用于发布 FatalSubsystemErrorEvent
        :param enabled: 是否启用后台监控
        :param heartbeat_interval_seconds: 建议心跳间隔
        :param timeout_seconds: 心跳超时时间
        :param check_interval_seconds: 后台扫描间隔
        '''
        self.event_bus = event_bus
        self.enabled = bool(enabled)
        self.heartbeat_interval_seconds = self._positive_float(
            heartbeat_interval_seconds,
            self.DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
        )
        self.timeout_seconds = self._positive_float(timeout_seconds, self.DEFAULT_TIMEOUT_SECONDS)
        self.check_interval_seconds = self._positive_float(
            check_interval_seconds,
            self.DEFAULT_CHECK_INTERVAL_SECONDS,
        )

        self._lock = threading.RLock()
        self._components: Dict[str, WatchdogComponent] = {}
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @staticmethod
    def _positive_float(value: object, default: float) -> float:
        '''
        :brief 解析正数配置
        '''
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
        return default

    @classmethod
    def from_config(cls, event_bus: EventBus, config: Optional[dict]) -> "WatchdogService":
        '''
        :brief 从 system.json resilience.watchdog 配置创建服务
        '''
        cfg = config or {}
        return cls(
            event_bus,
            enabled=cfg.get("enabled", False),
            heartbeat_interval_seconds=cfg.get(
                "heartbeat_interval_seconds",
                cls.DEFAULT_HEARTBEAT_INTERVAL_SECONDS,
            ),
            timeout_seconds=cfg.get("timeout_seconds", cls.DEFAULT_TIMEOUT_SECONDS),
            check_interval_seconds=cfg.get(
                "check_interval_seconds",
                cls.DEFAULT_CHECK_INTERVAL_SECONDS,
            ),
        )

    def start(self) -> None:
        '''
        :brief 启动后台监控线程（幂等）
        '''
        if not self.enabled:
            logger.info("[Watchdog] Software watchdog disabled")
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._monitor_loop,
                name="WatchdogService",
                daemon=True,
            )
            self._thread.start()
        logger.info(
            "[Watchdog] Started: heartbeat_interval=%.2fs timeout=%.2fs check_interval=%.2fs",
            self.heartbeat_interval_seconds,
            self.timeout_seconds,
            self.check_interval_seconds,
        )

    def stop(self) -> None:
        '''
        :brief 停止后台监控线程（幂等）
        '''
        with self._lock:
            thread = self._thread
            self._thread = None
            self._stop_event.set()
        if thread and thread.is_alive() and threading.current_thread() != thread:
            thread.join(timeout=max(1.0, self.check_interval_seconds * 2))
            if thread.is_alive():
                logger.warning("[Watchdog] Monitor thread did not stop within timeout")

    def register(
        self,
        component_name: str,
        *,
        timeout_seconds: Optional[float] = None,
        heartbeat_interval_seconds: Optional[float] = None,
    ) -> None:
        '''
        :brief 注册组件并初始化心跳
        :param component_name: 组件/子模块名称
        :param timeout_seconds: 可选组件级超时
        :param heartbeat_interval_seconds: 可选组件级建议心跳间隔
        '''
        name = self._normalize_name(component_name)
        now_mono = time.monotonic()
        now_wall = time.time()
        component = WatchdogComponent(
            name=name,
            timeout_seconds=self._positive_float(timeout_seconds, self.timeout_seconds),
            heartbeat_interval_seconds=self._positive_float(
                heartbeat_interval_seconds,
                self.heartbeat_interval_seconds,
            ),
            last_heartbeat_monotonic=now_mono,
            last_heartbeat_ts=now_wall,
        )
        with self._lock:
            self._components[name] = component
        logger.debug("[Watchdog] Registered component: %s", name)

    def unregister(self, component_name: str) -> None:
        '''
        :brief 注销组件
        '''
        name = self._normalize_name(component_name)
        with self._lock:
            self._components.pop(name, None)
        logger.debug("[Watchdog] Unregistered component: %s", name)

    def heartbeat(self, component_name: str, timestamp: Optional[float] = None) -> None:
        '''
        :brief 上报组件心跳
        :param component_name: 组件/子模块名称
        :param timestamp: 可选 Unix 时间戳；不传则使用当前时间
        '''
        name = self._normalize_name(component_name)
        now_mono = time.monotonic()
        now_wall = float(timestamp) if timestamp is not None else time.time()
        with self._lock:
            component = self._components.get(name)
            if component is None:
                return
            component.last_heartbeat_monotonic = now_mono
            component.last_heartbeat_ts = now_wall
            component.missed = False

    def snapshot(self) -> Dict[str, Dict[str, object]]:
        '''
        :brief 获取组件状态快照，供测试/监控读取
        '''
        now = time.monotonic()
        with self._lock:
            return {
                name: {
                    "last_heartbeat_ts": comp.last_heartbeat_ts,
                    "age_seconds": max(0.0, now - comp.last_heartbeat_monotonic),
                    "timeout_seconds": comp.timeout_seconds,
                    "heartbeat_interval_seconds": comp.heartbeat_interval_seconds,
                    "missed": comp.missed,
                }
                for name, comp in self._components.items()
            }

    def _monitor_loop(self) -> None:
        '''
        :brief 后台扫描循环
        '''
        while not self._stop_event.wait(self.check_interval_seconds):
            try:
                self._check_components()
            except Exception:
                logger.exception("[Watchdog] Monitor loop check failed")

    def _check_components(self) -> None:
        '''
        :brief 检查所有组件并发布超时事件
        '''
        now_mono = time.monotonic()
        timed_out = []
        with self._lock:
            for component in self._components.values():
                age = now_mono - component.last_heartbeat_monotonic
                if age <= component.timeout_seconds or component.missed:
                    continue
                component.missed = True
                timed_out.append((component.name, age, component.timeout_seconds, component.last_heartbeat_ts))

        for name, age, timeout, last_ts in timed_out:
            self._publish_timeout(name, age, timeout, last_ts)

    def _publish_timeout(self, component_name: str, age_seconds: float, timeout_seconds: float, last_ts: float) -> None:
        '''
        :brief 发布组件心跳超时致命事件
        '''
        message = f"Watchdog heartbeat timeout for '{component_name}'"
        detail = (
            f"last_heartbeat_ts={last_ts:.3f}, "
            f"age_seconds={age_seconds:.3f}, timeout_seconds={timeout_seconds:.3f}"
        )
        logger.critical("[Watchdog] %s | %s", message, detail)
        self.event_bus.publish(
            FatalSubsystemErrorEvent(
                source="WatchdogService",
                error_code="RES_WD_TIMEOUT",
                message=message,
                detail=detail,
                module=component_name,
            )
        )

    @staticmethod
    def _normalize_name(component_name: str) -> str:
        '''
        :brief 标准化组件名
        '''
        name = str(component_name or "").strip()
        if not name:
            raise ValueError("component_name must not be empty")
        return name


__all__ = ["WatchdogService", "WatchdogComponent"]
