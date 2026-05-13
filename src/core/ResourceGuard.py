"""
:brief RES-07 资源监控守护
:desc 后台采集温度、内存、磁盘与电池指标，触发降级/SAFE 和轻量资源保护动作。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief RES-07 ResourceGuard 初始实现
"""

from __future__ import annotations

import gc
import logging
import shutil
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from core.EventBus import EventBus
from core.StateStore import StateStore
from core.pub.event.errors import ControllerErrorEvent
from core.pub.event.resource import (
    ResourceActionEvent,
    ResourceReturnHomeRequestEvent,
    ResourceSnapshotEvent,
    ResourceWarningEvent,
)
from core.pub.states.resource import (
    KEY_RESOURCE_BATTERY_PERCENT,
    KEY_RESOURCE_CPU_TEMP_C,
    KEY_RESOURCE_DISK_PERCENT,
    KEY_RESOURCE_LAST_ACTION,
    KEY_RESOURCE_LAST_WARNING,
    KEY_RESOURCE_LOG_HEAVY_PAUSED,
    KEY_RESOURCE_MEMORY_PERCENT,
)
from core.pub.states.system import SYSTEM_MODE_DEGRADED, SYSTEM_MODE_SAFE

logger = logging.getLogger(__name__)

MetricReader = Callable[[], Optional[float]]
ModeChangeCallback = Callable[[str, str, str], bool]


@dataclass
class ResourceMetrics:
    """资源指标快照。None 表示平台不支持或当前未知。"""

    cpu_temp_c: Optional[float] = None
    memory_percent: Optional[float] = None
    disk_percent: Optional[float] = None
    battery_percent: Optional[float] = None
    battery_mv: Optional[float] = None


class ResourceGuard:
    """
    :brief 资源监控守护服务
    :desc 后台线程执行指标采集和策略判断，避免在 EventBus handler 中阻塞。
    """

    DEFAULT_CONFIG: Dict[str, Any] = {
        "enabled": False,
        "check_interval_seconds": 10.0,
        "cpu_temp_degraded_c": 75.0,
        "cpu_temp_safe_c": 85.0,
        "memory_warning_percent": 85.0,
        "disk_warning_percent": 90.0,
        "battery_low_percent": 15.0,
        "battery_safe_percent": 8.0,
        "battery_voltage_empty_mv": 9900.0,
        "battery_voltage_full_mv": 12600.0,
        "disk_path": ".",
        "cleanup_logs_enabled": True,
        "cleanup_logs_older_than_days": 14,
        "cleanup_logs_max_files": 20,
        "return_home_enabled": True,
    }

    def __init__(
        self,
        event_bus: EventBus,
        state_store: StateStore,
        *,
        config: Optional[Dict[str, Any]] = None,
        mode_change_callback: Optional[ModeChangeCallback] = None,
        cpu_temp_reader: Optional[MetricReader] = None,
        memory_reader: Optional[MetricReader] = None,
        disk_reader: Optional[MetricReader] = None,
        battery_reader: Optional[Callable[[], Any]] = None,
        return_home_available_reader: Optional[Callable[[], bool]] = None,
        gc_collect: Callable[[], int] = gc.collect,
        log_dir: Optional[Path] = None,
    ):
        self.event_bus = event_bus
        self.state_store = state_store
        merged = dict(self.DEFAULT_CONFIG)
        merged.update(config or {})
        self.config = merged
        self.enabled = bool(merged.get("enabled", False))
        self.check_interval_seconds = self._positive_float(
            merged.get("check_interval_seconds"),
            self.DEFAULT_CONFIG["check_interval_seconds"],
        )
        self.mode_change_callback = mode_change_callback
        self.cpu_temp_reader = cpu_temp_reader or self._read_cpu_temp_c
        self.memory_reader = memory_reader or self._read_memory_percent
        self.disk_reader = disk_reader or self._read_disk_percent
        self.battery_reader = battery_reader
        self.return_home_available_reader = return_home_available_reader or (lambda: False)
        self.gc_collect = gc_collect
        self.log_dir = log_dir or Path("logs")

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        self._active_conditions: set[str] = set()

    @classmethod
    def from_system_config(
        cls,
        event_bus: EventBus,
        state_store: StateStore,
        system_config: Optional[Dict[str, Any]],
        **kwargs: Any,
    ) -> "ResourceGuard":
        """
        :brief 从 system.json resilience.resource_guard 创建服务
        """
        cfg = ((system_config or {}).get("resilience", {}) or {}).get("resource_guard", {}) or {}
        logging_cfg = (system_config or {}).get("logging", {}) or {}
        log_dir = kwargs.pop("log_dir", Path(str(logging_cfg.get("log_dir", "logs"))))
        return cls(event_bus, state_store, config=cfg, log_dir=log_dir, **kwargs)

    @staticmethod
    def _positive_float(value: object, default: float) -> float:
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
        return float(default)

    @staticmethod
    def _threshold(value: object, default: float) -> float:
        if isinstance(value, (int, float)):
            return float(value)
        return float(default)

    def start(self) -> None:
        """启动后台监控线程（幂等）。"""
        if not self.enabled:
            logger.info("[ResourceGuard] disabled")
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._monitor_loop, name="ResourceGuard", daemon=True)
            self._thread.start()
        logger.info("[ResourceGuard] started: interval=%.2fs", self.check_interval_seconds)

    def stop(self) -> None:
        """停止后台监控线程（幂等）。"""
        with self._lock:
            thread = self._thread
            self._thread = None
            self._stop_event.set()
        if thread and thread.is_alive() and threading.current_thread() != thread:
            thread.join(timeout=max(1.0, self.check_interval_seconds * 2))
            if thread.is_alive():
                logger.warning("[ResourceGuard] monitor thread did not stop within timeout")

    def check_once(self) -> ResourceMetrics:
        """采集一次指标并执行策略，供测试和手动巡检调用。"""
        metrics = self.collect_metrics()
        self._store_snapshot(metrics)
        self.event_bus.publish(ResourceSnapshotEvent(source="ResourceGuard", metrics=self._metrics_dict(metrics)))
        self._evaluate(metrics)
        return metrics

    def collect_metrics(self) -> ResourceMetrics:
        """采集平台安全指标。"""
        battery_percent, battery_mv = self._read_battery()
        return ResourceMetrics(
            cpu_temp_c=self._safe_read("cpu_temp", self.cpu_temp_reader),
            memory_percent=self._safe_read("memory", self.memory_reader),
            disk_percent=self._safe_read("disk", self.disk_reader),
            battery_percent=battery_percent,
            battery_mv=battery_mv,
        )

    def _monitor_loop(self) -> None:
        while not self._stop_event.wait(self.check_interval_seconds):
            try:
                self.check_once()
            except Exception as exc:
                logger.exception("[ResourceGuard] monitor check failed")
                self.event_bus.publish(
                    ControllerErrorEvent(
                        source="ResourceGuard",
                        context="resource_guard.check",
                        message=str(exc),
                        detail=exc.__class__.__name__,
                    )
                )

    def _safe_read(self, name: str, reader: MetricReader) -> Optional[float]:
        try:
            value = reader()
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("[ResourceGuard] %s metric unavailable: %s", name, exc)
            self.event_bus.publish(
                ControllerErrorEvent(
                    source="ResourceGuard",
                    context=f"resource_guard.{name}",
                    message=str(exc),
                    detail=exc.__class__.__name__,
                )
            )
            return None
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            logger.warning("[ResourceGuard] %s metric invalid: %s", name, exc)
            self.event_bus.publish(
                ControllerErrorEvent(
                    source="ResourceGuard",
                    context=f"resource_guard.{name}",
                    message=str(exc),
                    detail=exc.__class__.__name__,
                )
            )
            return None

    def _read_battery(self) -> tuple[Optional[float], Optional[float]]:
        if self.battery_reader is None:
            return None, None
        try:
            raw = self.battery_reader()
        except (OSError, RuntimeError, ValueError, AttributeError) as exc:
            logger.warning("[ResourceGuard] battery metric unavailable: %s", exc)
            self.event_bus.publish(
                ControllerErrorEvent(
                    source="ResourceGuard",
                    context="resource_guard.battery",
                    message=str(exc),
                    detail=exc.__class__.__name__,
                )
            )
            return None, None
        return self._normalize_battery(raw)

    def _normalize_battery(self, raw: Any) -> tuple[Optional[float], Optional[float]]:
        if raw is None:
            return None, None
        if isinstance(raw, dict):
            percent = raw.get("percent")
            mv = raw.get("mv", raw.get("voltage_mv"))
            return self._coerce_percent(percent), self._coerce_float(mv)
        if isinstance(raw, (tuple, list)) and raw:
            if len(raw) >= 2:
                return self._coerce_percent(raw[0]), self._coerce_float(raw[1])
            raw = raw[0]
        value = self._coerce_float(raw)
        if value is None:
            return None, None
        if 0.0 <= value <= 100.0:
            return value, None
        empty = self._threshold(
            self.config.get("battery_voltage_empty_mv"), self.DEFAULT_CONFIG["battery_voltage_empty_mv"]
        )
        full = self._threshold(
            self.config.get("battery_voltage_full_mv"), self.DEFAULT_CONFIG["battery_voltage_full_mv"]
        )
        if full <= empty:
            return None, value
        percent = max(0.0, min(100.0, (value - empty) * 100.0 / (full - empty)))
        return percent, value

    @staticmethod
    def _coerce_float(value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _coerce_percent(self, value: Any) -> Optional[float]:
        result = self._coerce_float(value)
        if result is None:
            return None
        return max(0.0, min(100.0, result))

    def _store_snapshot(self, metrics: ResourceMetrics) -> None:
        self.state_store.set(KEY_RESOURCE_CPU_TEMP_C, metrics.cpu_temp_c)
        self.state_store.set(KEY_RESOURCE_MEMORY_PERCENT, metrics.memory_percent)
        self.state_store.set(KEY_RESOURCE_DISK_PERCENT, metrics.disk_percent)
        self.state_store.set(KEY_RESOURCE_BATTERY_PERCENT, metrics.battery_percent)

    def _evaluate(self, metrics: ResourceMetrics) -> None:
        temp = metrics.cpu_temp_c
        if temp is not None:
            safe_c = self._threshold(self.config.get("cpu_temp_safe_c"), self.DEFAULT_CONFIG["cpu_temp_safe_c"])
            degraded_c = self._threshold(
                self.config.get("cpu_temp_degraded_c"), self.DEFAULT_CONFIG["cpu_temp_degraded_c"]
            )
            if temp > safe_c:
                self._warn_once("cpu_temp_safe", "CRITICAL", f"CPU temperature {temp:.1f}C > {safe_c:.1f}C", metrics)
                self._transition(SYSTEM_MODE_SAFE, f"resource_cpu_temp:{temp:.1f}C")
            elif temp > degraded_c:
                self._warn_once(
                    "cpu_temp_degraded", "WARNING", f"CPU temperature {temp:.1f}C > {degraded_c:.1f}C", metrics
                )
                self._transition(SYSTEM_MODE_DEGRADED, f"resource_cpu_temp:{temp:.1f}C")

        memory = metrics.memory_percent
        if memory is not None:
            limit = self._threshold(
                self.config.get("memory_warning_percent"), self.DEFAULT_CONFIG["memory_warning_percent"]
            )
            if memory > limit and self._warn_once(
                "memory_high",
                "WARNING",
                f"Memory usage {memory:.1f}% > {limit:.1f}%",
                metrics,
            ):
                collected = self.gc_collect()
                self._publish_action("gc_collect", f"collected={collected}")

        disk = metrics.disk_percent
        if disk is not None:
            limit = self._threshold(
                self.config.get("disk_warning_percent"), self.DEFAULT_CONFIG["disk_warning_percent"]
            )
            if disk > limit:
                self.state_store.set(KEY_RESOURCE_LOG_HEAVY_PAUSED, True)
                if self._warn_once("disk_high", "WARNING", f"Disk usage {disk:.1f}% > {limit:.1f}%", metrics):
                    deleted = self._cleanup_logs_if_safe()
                    self._publish_action("pause_log_heavy_tasks", f"cleanup_deleted={deleted}")

        battery = metrics.battery_percent
        if battery is not None:
            safe_limit = self._threshold(
                self.config.get("battery_safe_percent"), self.DEFAULT_CONFIG["battery_safe_percent"]
            )
            low_limit = self._threshold(
                self.config.get("battery_low_percent"), self.DEFAULT_CONFIG["battery_low_percent"]
            )
            if battery < safe_limit:
                self._warn_once("battery_safe", "CRITICAL", f"Battery {battery:.1f}% < {safe_limit:.1f}%", metrics)
                self._transition(SYSTEM_MODE_SAFE, f"resource_battery:{battery:.1f}%")
            elif battery < low_limit:
                first_warning = self._warn_once(
                    "battery_low",
                    "WARNING",
                    f"Battery {battery:.1f}% < {low_limit:.1f}%",
                    metrics,
                )
                if self._return_home_available():
                    if first_warning:
                        self.event_bus.publish(
                            ResourceReturnHomeRequestEvent(
                                source="ResourceGuard",
                                reason=f"battery_low:{battery:.1f}%",
                                battery_percent=battery,
                            )
                        )
                        self._publish_action("return_home_request", f"battery={battery:.1f}%")
                else:
                    self._transition(SYSTEM_MODE_DEGRADED, f"resource_battery:{battery:.1f}%")

    def _warn_once(self, condition: str, level: str, message: str, metrics: ResourceMetrics) -> bool:
        with self._lock:
            if condition in self._active_conditions:
                return False
            self._active_conditions.add(condition)
        self.state_store.set(KEY_RESOURCE_LAST_WARNING, condition)
        logger.warning("[ResourceGuard] %s", message)
        self.event_bus.publish(
            ResourceWarningEvent(
                source="ResourceGuard",
                resource=condition,
                level=level,
                message=message,
                metrics=self._metrics_dict(metrics),
            )
        )
        return True

    def _publish_action(self, action: str, detail: str) -> None:
        self.state_store.set(KEY_RESOURCE_LAST_ACTION, action)
        self.event_bus.publish(ResourceActionEvent(source="ResourceGuard", action=action, detail=detail))

    def _transition(self, mode: str, reason: str) -> None:
        if self.mode_change_callback is not None:
            self.mode_change_callback(mode, reason, "ResourceGuard")

    def _return_home_available(self) -> bool:
        if not bool(self.config.get("return_home_enabled", True)):
            return False
        try:
            return bool(self.return_home_available_reader())
        except (RuntimeError, ValueError, AttributeError) as exc:
            logger.warning("[ResourceGuard] return-home availability check failed: %s", exc)
            return False

    def _cleanup_logs_if_safe(self) -> int:
        if not bool(self.config.get("cleanup_logs_enabled", True)):
            return 0
        log_dir = self.log_dir
        if not log_dir.exists() or not log_dir.is_dir():
            return 0
        older_days = int(self.config.get("cleanup_logs_older_than_days", 14))
        max_files = int(self.config.get("cleanup_logs_max_files", 20))
        if older_days < 1 or max_files < 1:
            return 0
        cutoff = time.time() - older_days * 86400
        deleted = 0
        for path in sorted(log_dir.glob("**/*"), key=lambda item: item.stat().st_mtime if item.exists() else 0):
            if deleted >= max_files:
                break
            if not path.is_file() or path.suffix.lower() not in {".log", ".gz", ".jsonl", ".txt"}:
                continue
            try:
                if path.stat().st_mtime > cutoff:
                    continue
                path.unlink()
                deleted += 1
            except OSError as exc:
                logger.warning("[ResourceGuard] log cleanup failed for %s: %s", path, exc)
        return deleted

    def _read_cpu_temp_c(self) -> Optional[float]:
        if sys.platform.startswith("linux"):
            candidates = [Path("/sys/class/thermal/thermal_zone0/temp")]
            candidates.extend(Path("/sys/class/thermal").glob("thermal_zone*/temp"))
            for path in candidates:
                try:
                    raw = path.read_text(encoding="utf-8").strip()
                    value = float(raw)
                    return value / 1000.0 if value > 1000 else value
                except (OSError, ValueError):
                    continue
        try:
            import psutil  # type: ignore
        except ImportError:
            return None
        temps = getattr(psutil, "sensors_temperatures", lambda: {})()
        for entries in temps.values():
            for entry in entries:
                current = getattr(entry, "current", None)
                if current is not None:
                    return float(current)
        return None

    def _read_memory_percent(self) -> Optional[float]:
        try:
            import psutil  # type: ignore
        except ImportError:
            return None
        return float(psutil.virtual_memory().percent)

    def _read_disk_percent(self) -> Optional[float]:
        disk_path = str(self.config.get("disk_path", "."))
        usage = shutil.disk_usage(disk_path)
        if usage.total <= 0:
            return None
        return float((usage.used / usage.total) * 100.0)

    @staticmethod
    def _metrics_dict(metrics: ResourceMetrics) -> Dict[str, Optional[float]]:
        return {
            "cpu_temp_c": metrics.cpu_temp_c,
            "memory_percent": metrics.memory_percent,
            "disk_percent": metrics.disk_percent,
            "battery_percent": metrics.battery_percent,
            "battery_mv": metrics.battery_mv,
        }
