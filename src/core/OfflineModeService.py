"""
:brief RES-08 离线模式与本地降级服务
:desc 监控后端/MQTT/WS 连通性，超时进入 DEGRADED 离线行为，并维护轻量本地环形缓冲。

:author AI
:date 2026/04/27
:version 1.0.0
:history
    1.0.0 - 2026/04/27
        :brief 添加离线监控、固定大小事件/日志缓冲和重连 flush hook
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Iterable, List, Optional

from core.EventBus import Event, EventBus
from core.StateStore import StateStore
from core.pub.event.lifecycle import (
    ConnectivityStatusEvent,
    OfflineBufferFlushEvent,
)
from core.pub.states.system import (
    KEY_SYSTEM_CONNECTIVITY,
    KEY_SYSTEM_CONNECTIVITY_DETAIL,
    KEY_SYSTEM_LAST_BACKEND_HEARTBEAT,
    KEY_SYSTEM_OFFLINE,
    KEY_SYSTEM_OFFLINE_BUFFER_DROPPED,
    KEY_SYSTEM_OFFLINE_BUFFER_SIZE,
    KEY_SYSTEM_OFFLINE_CACHE_PATH,
    KEY_SYSTEM_OFFLINE_FLUSH_PENDING,
    KEY_SYSTEM_OFFLINE_LAST_FLUSH_STATUS,
    SYSTEM_MODE_DEGRADED,
    SYSTEM_MODE_NORMAL,
    SYSTEM_MODE_SAFE,
)


logger = logging.getLogger(__name__)

FlushHook = Callable[[Dict[str, Any]], bool]
ModeTransitionHook = Callable[[str, str, str], bool]
FatalStateHook = Callable[[], bool]


@dataclass
class ConnectivityChannel:
    """
    :brief 单个连接通道状态
    """

    name: str
    connected: bool = False
    last_heartbeat_monotonic: float = 0.0
    last_heartbeat_ts: float = 0.0
    metadata: Dict[str, Any] | None = None


class LocalRingBuffer:
    """
    :brief 轻量固定大小本地环形缓冲
    """

    def __init__(
        self,
        max_records: int = 500,
        *,
        cache_path: Optional[Path] = None,
        persist_enabled: bool = True,
    ):
        self.max_records = max(1, int(max_records or 500))
        self.cache_path = cache_path
        self.persist_enabled = bool(persist_enabled and cache_path)
        self._records: Deque[Dict[str, Any]] = deque(maxlen=self.max_records)
        self._lock = threading.RLock()
        self.dropped_count = 0
        if self.persist_enabled and self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._load_cache()

    def append(self, record: Dict[str, Any]) -> None:
        """
        :brief 写入单条记录，超过容量时丢弃最旧项
        """
        safe_record = self._sanitize(record)
        with self._lock:
            was_full = len(self._records) >= self.max_records
            self._records.append(safe_record)
            if was_full:
                self.dropped_count += 1
            if self.persist_enabled:
                if was_full:
                    self._rewrite_cache_locked()
                else:
                    self._append_cache_locked(safe_record)

    def snapshot(self) -> List[Dict[str, Any]]:
        """
        :brief 返回当前缓冲快照
        """
        with self._lock:
            return list(self._records)

    def clear(self) -> None:
        """
        :brief 清空内存与文件缓存
        """
        with self._lock:
            self._records.clear()
            if self.persist_enabled and self.cache_path:
                self.cache_path.write_text("", encoding="utf-8")

    def __len__(self) -> int:
        with self._lock:
            return len(self._records)

    def _append_cache_locked(self, record: Dict[str, Any]) -> None:
        if not self.cache_path:
            return
        with self.cache_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def _load_cache(self) -> None:
        if not self.cache_path or not self.cache_path.exists():
            return
        try:
            with self.cache_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    self._records.append(self._sanitize(json.loads(line)))
            if len(self._records) >= self.max_records:
                self._rewrite_cache_locked()
        except Exception:
            self._records.clear()

    def _rewrite_cache_locked(self) -> None:
        if not self.cache_path:
            return
        lines = [json.dumps(record, ensure_ascii=False, default=str) for record in self._records]
        self.cache_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    @classmethod
    def _sanitize(cls, value: Any, depth: int = 0) -> Any:
        if depth > 4:
            return repr(value)[:160]
        if value is None or isinstance(value, (bool, int, float)):
            return value
        if isinstance(value, str):
            return value[:500]
        if isinstance(value, dict):
            return {str(k)[:80]: cls._sanitize(v, depth + 1) for k, v in list(value.items())[:40]}
        if isinstance(value, (list, tuple, set)):
            return [cls._sanitize(v, depth + 1) for v in list(value)[:40]]
        return repr(value)[:200]


class OfflineLogBufferHandler(logging.Handler):
    """
    :brief 离线期间将日志摘要写入本地环形缓冲
    """

    def __init__(self, service: "OfflineModeService"):
        super().__init__(level=logging.INFO)
        self.service = service

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if not self.service.is_offline:
                return
            self.service.append_record(
                {
                    "type": "log",
                    "timestamp": record.created,
                    "level": record.levelname,
                    "logger": record.name,
                    "message": self.format(record),
                }
            )
        except Exception:
            pass


class OfflineModeService:
    """
    :brief 后端连接监控与离线降级服务
    :desc
        任一后端链路心跳可维持在线；所有 backend/mqtt/ws 链路超过 timeout
        未连接时进入离线 DEGRADED 行为。重连后在无 active fatal 且当前非 SAFE 时恢复 NORMAL。
    """

    DEFAULT_TIMEOUT_SECONDS = 30.0
    DEFAULT_CHECK_INTERVAL_SECONDS = 1.0
    DEFAULT_BUFFER_MAX_RECORDS = 500

    def __init__(
        self,
        event_bus: EventBus,
        state_store: StateStore,
        *,
        enabled: bool = True,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        check_interval_seconds: float = DEFAULT_CHECK_INTERVAL_SECONDS,
        monitored_channels: Iterable[str] = ("backend", "mqtt", "ws"),
        buffer_max_records: int = DEFAULT_BUFFER_MAX_RECORDS,
        cache_path: Optional[Path] = None,
        persist_enabled: bool = True,
        mode_transition_hook: Optional[ModeTransitionHook] = None,
        flush_hook: Optional[FlushHook] = None,
        has_active_fatal_hook: Optional[FatalStateHook] = None,
    ):
        self.event_bus = event_bus
        self.state_store = state_store
        self.enabled = bool(enabled)
        self.timeout_seconds = self._positive_float(timeout_seconds, self.DEFAULT_TIMEOUT_SECONDS)
        self.check_interval_seconds = self._positive_float(check_interval_seconds, self.DEFAULT_CHECK_INTERVAL_SECONDS)
        self.mode_transition_hook = mode_transition_hook
        self.flush_hook = flush_hook
        self.has_active_fatal_hook = has_active_fatal_hook or (lambda: False)
        self.buffer = LocalRingBuffer(
            buffer_max_records,
            cache_path=cache_path,
            persist_enabled=persist_enabled,
        )
        now_mono = time.monotonic()
        now_wall = time.time()
        self._channels: Dict[str, ConnectivityChannel] = {
            str(name).strip().lower(): ConnectivityChannel(
                name=str(name).strip().lower(),
                last_heartbeat_monotonic=now_mono,
                last_heartbeat_ts=now_wall,
                metadata={},
            )
            for name in monitored_channels
            if str(name).strip()
        }
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._offline = False
        self._subscribed = False
        self._log_handler: Optional[OfflineLogBufferHandler] = None
        self._last_flush_status = "never"
        self._update_states()

    @property
    def is_offline(self) -> bool:
        with self._lock:
            return self._offline

    @classmethod
    def from_config(
        cls,
        event_bus: EventBus,
        state_store: StateStore,
        config: Optional[dict],
        *,
        mode_transition_hook: Optional[ModeTransitionHook] = None,
        flush_hook: Optional[FlushHook] = None,
        has_active_fatal_hook: Optional[FatalStateHook] = None,
        project_root: Optional[Path] = None,
    ) -> "OfflineModeService":
        """
        :brief 从 system.json resilience.offline_mode 配置创建服务
        """
        cfg = config or {}
        root = project_root or Path.cwd()
        cache_file = str(cfg.get("cache_file", "logs/offline-buffer.jsonl"))
        cache_path = Path(cache_file)
        if not cache_path.is_absolute():
            cache_path = root / cache_path
        return cls(
            event_bus,
            state_store,
            enabled=cfg.get("enabled", True),
            timeout_seconds=cfg.get("timeout_seconds", cls.DEFAULT_TIMEOUT_SECONDS),
            check_interval_seconds=cfg.get("check_interval_seconds", cls.DEFAULT_CHECK_INTERVAL_SECONDS),
            monitored_channels=cfg.get("monitored_channels", ["backend", "mqtt", "ws"]),
            buffer_max_records=cfg.get("buffer_max_records", cls.DEFAULT_BUFFER_MAX_RECORDS),
            cache_path=cache_path,
            persist_enabled=cfg.get("persist_enabled", True),
            mode_transition_hook=mode_transition_hook,
            flush_hook=flush_hook,
            has_active_fatal_hook=has_active_fatal_hook,
        )

    def start(self) -> None:
        """
        :brief 启动后台监控线程并订阅事件（幂等）
        """
        if not self.enabled:
            logger.info("[OfflineMode] Disabled by config")
            return
        self._subscribe()
        self._install_log_handler()
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._monitor_loop,
                name="OfflineModeService",
                daemon=True,
            )
            self._thread.start()
        logger.info(
            "[OfflineMode] Started: timeout=%.1fs check_interval=%.1fs cache=%s",
            self.timeout_seconds,
            self.check_interval_seconds,
            self.buffer.cache_path,
        )

    def stop(self) -> None:
        """
        :brief 停止后台监控线程并取消订阅
        """
        with self._lock:
            thread = self._thread
            self._thread = None
            self._stop_event.set()
        if thread and thread.is_alive() and threading.current_thread() != thread:
            thread.join(timeout=max(1.0, self.check_interval_seconds * 2))
        self._uninstall_log_handler()
        self._unsubscribe()

    def heartbeat(
        self,
        channel: str = "backend",
        *,
        connected: bool = True,
        timestamp: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
        source: str = "OfflineModeService",
    ) -> None:
        """
        :brief 上报后端/MQTT/WS 心跳或连接状态
        """
        name = self._normalize_channel(channel)
        now_mono = time.monotonic()
        now_wall = float(timestamp) if timestamp is not None else time.time()
        with self._lock:
            channel_state = self._channels.setdefault(name, ConnectivityChannel(name=name, metadata={}))
            channel_state.connected = bool(connected)
            channel_state.last_heartbeat_monotonic = now_mono
            channel_state.last_heartbeat_ts = now_wall
            channel_state.metadata = metadata or {}
            if name == "backend":
                self.state_store.set(KEY_SYSTEM_LAST_BACKEND_HEARTBEAT, now_wall)
        self._evaluate_connectivity(now_mono, source=source)

    def append_record(self, record: Dict[str, Any]) -> None:
        """
        :brief 写入本地离线缓冲
        """
        self.buffer.append(record)
        self._update_states()

    def check_once(self, now_monotonic: Optional[float] = None) -> None:
        """
        :brief 执行一次连通性扫描，供测试和主循环手动调用
        """
        self._evaluate_connectivity(now_monotonic or time.monotonic(), source="OfflineModeService")

    def snapshot(self) -> Dict[str, Any]:
        """
        :brief 返回服务状态快照
        """
        with self._lock:
            return {
                "offline": self._offline,
                "timeout_seconds": self.timeout_seconds,
                "channels": {name: asdict(channel) for name, channel in self._channels.items()},
                "buffer_size": len(self.buffer),
                "buffer_dropped": self.buffer.dropped_count,
                "cache_path": str(self.buffer.cache_path) if self.buffer.cache_path else "",
                "last_flush_status": self._last_flush_status,
            }

    def _monitor_loop(self) -> None:
        while not self._stop_event.wait(self.check_interval_seconds):
            try:
                self.check_once()
            except Exception:
                logger.exception("[OfflineMode] Connectivity check failed")

    def _evaluate_connectivity(self, now_mono: float, *, source: str) -> None:
        with self._lock:
            online = any(
                channel.connected and (now_mono - channel.last_heartbeat_monotonic) <= self.timeout_seconds
                for channel in self._channels.values()
            )
            all_channels_stale = all(
                (now_mono - channel.last_heartbeat_monotonic) > self.timeout_seconds
                for channel in self._channels.values()
            )
            offline = (not online) and all_channels_stale
            was_offline = self._offline
            if offline == was_offline:
                self._update_states_locked()
                return
            self._offline = offline

        if offline:
            self._enter_offline(source=source)
        else:
            self._enter_online(source=source)
        self._update_states()

    def _enter_offline(self, *, source: str) -> None:
        reason = f"connectivity_timeout:{self.timeout_seconds:g}s"
        logger.warning("[OfflineMode] Entering offline/degraded mode: %s", reason)
        self.append_record(
            {
                "type": "connectivity",
                "status": "offline",
                "reason": reason,
                "timestamp": time.time(),
                "channels": self._channel_summary(),
            }
        )
        self.event_bus.publish(
            ConnectivityStatusEvent(
                source=source,
                status="offline",
                offline=True,
                reason=reason,
                channels=self._channel_summary(),
                buffer_size=len(self.buffer),
            )
        )
        if self.mode_transition_hook:
            current_mode = str(self.state_store.get("system.mode", SYSTEM_MODE_NORMAL))
            if current_mode == SYSTEM_MODE_NORMAL:
                self.mode_transition_hook(SYSTEM_MODE_DEGRADED, reason, "OfflineModeService")

    def _enter_online(self, *, source: str) -> None:
        reason = "connectivity_restored"
        logger.info("[OfflineMode] Connectivity restored")
        self.event_bus.publish(
            ConnectivityStatusEvent(
                source=source,
                status="online",
                offline=False,
                reason=reason,
                channels=self._channel_summary(),
                buffer_size=len(self.buffer),
            )
        )
        self._flush_buffer()
        if self._can_restore_normal() and self.mode_transition_hook:
            self.mode_transition_hook(SYSTEM_MODE_NORMAL, reason, "OfflineModeService")

    def _flush_buffer(self) -> None:
        records = self.buffer.snapshot()
        if not records:
            self._last_flush_status = "empty"
            self.state_store.set(KEY_SYSTEM_OFFLINE_FLUSH_PENDING, False)
            self.state_store.set(KEY_SYSTEM_OFFLINE_LAST_FLUSH_STATUS, self._last_flush_status)
            return
        summary = {
            "type": "offline_buffer_flush",
            "timestamp": time.time(),
            "record_count": len(records),
            "dropped_count": self.buffer.dropped_count,
            "records": records,
        }
        flushed = False
        if self.flush_hook:
            try:
                flushed = bool(self.flush_hook(summary))
            except Exception as exc:
                logger.warning("[OfflineMode] Flush hook failed: %s", exc)
        if flushed:
            self.buffer.clear()
            self._last_flush_status = "queued"
            self.state_store.set(KEY_SYSTEM_OFFLINE_FLUSH_PENDING, False)
        else:
            self._last_flush_status = "pending_no_backend_hook"
            self.state_store.set(KEY_SYSTEM_OFFLINE_FLUSH_PENDING, True)
        self.state_store.set(KEY_SYSTEM_OFFLINE_LAST_FLUSH_STATUS, self._last_flush_status)
        self.event_bus.publish(
            OfflineBufferFlushEvent(
                source="OfflineModeService",
                record_count=len(records),
                dropped_count=self.buffer.dropped_count,
                flushed=flushed,
                status=self._last_flush_status,
                cache_path=str(self.buffer.cache_path or ""),
            )
        )

    def _can_restore_normal(self) -> bool:
        current_mode = str(self.state_store.get("system.mode", SYSTEM_MODE_NORMAL))
        if current_mode == SYSTEM_MODE_SAFE:
            return False
        if self.has_active_fatal_hook():
            return False
        return current_mode in (SYSTEM_MODE_DEGRADED, SYSTEM_MODE_NORMAL)

    def _on_any_event(self, event: Event) -> None:
        event_name = type(event).__name__
        if event_name == "ConnectivityHeartbeatEvent":
            self.heartbeat(
                getattr(event, "channel", "backend"),
                connected=getattr(event, "connected", True),
                timestamp=getattr(event, "timestamp", None),
                metadata=getattr(event, "metadata", {}) or {},
                source=getattr(event, "source", "unknown"),
            )
            return
        if event_name == "MqttConnectedEvent":
            self.heartbeat("mqtt", connected=True, source=getattr(event, "source", "mqtt_client"))
            return
        if event_name == "MqttDisconnectedEvent":
            self.heartbeat("mqtt", connected=False, source=getattr(event, "source", "mqtt_client"))
            return
        if event_name == "SystemModeChangeEvent":
            return
        if self.is_offline:
            self.append_record(self._event_to_record(event))

    def _event_to_record(self, event: Event) -> Dict[str, Any]:
        payload: Dict[str, Any] = {}
        try:
            payload = dict(vars(event))
            payload.pop("event_id", None)
            payload.pop("timestamp", None)
        except Exception:
            payload = {"repr": repr(event)}
        return {
            "type": "event",
            "event_type": type(event).__name__,
            "event_id": getattr(event, "event_id", ""),
            "source": getattr(event, "source", ""),
            "timestamp": getattr(event, "timestamp", time.time()),
            "payload": payload,
        }

    def _subscribe(self) -> None:
        if self._subscribed:
            return
        self.event_bus.subscribe(Event, self._on_any_event)
        self._subscribed = True

    def _unsubscribe(self) -> None:
        if not self._subscribed:
            return
        self.event_bus.unsubscribe(Event, self._on_any_event)
        self._subscribed = False

    def _install_log_handler(self) -> None:
        if self._log_handler is not None:
            return
        handler = OfflineLogBufferHandler(self)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logging.getLogger().addHandler(handler)
        self._log_handler = handler

    def _uninstall_log_handler(self) -> None:
        if self._log_handler is None:
            return
        logging.getLogger().removeHandler(self._log_handler)
        self._log_handler = None

    def _channel_summary(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            now = time.monotonic()
            return {
                name: {
                    "connected": channel.connected,
                    "age_seconds": max(0.0, now - channel.last_heartbeat_monotonic),
                    "last_heartbeat_ts": channel.last_heartbeat_ts,
                    "metadata": channel.metadata or {},
                }
                for name, channel in self._channels.items()
            }

    def _update_states(self) -> None:
        with self._lock:
            self._update_states_locked()

    def _update_states_locked(self) -> None:
        self.state_store.set(KEY_SYSTEM_OFFLINE, self._offline)
        self.state_store.set(KEY_SYSTEM_CONNECTIVITY, "offline" if self._offline else "online")
        self.state_store.set(KEY_SYSTEM_CONNECTIVITY_DETAIL, self._channel_summary())
        self.state_store.set(KEY_SYSTEM_OFFLINE_BUFFER_SIZE, len(self.buffer))
        self.state_store.set(KEY_SYSTEM_OFFLINE_BUFFER_DROPPED, self.buffer.dropped_count)
        self.state_store.set(KEY_SYSTEM_OFFLINE_CACHE_PATH, str(self.buffer.cache_path or ""))
        self.state_store.set(KEY_SYSTEM_OFFLINE_LAST_FLUSH_STATUS, self._last_flush_status)

    @staticmethod
    def _positive_float(value: object, default: float) -> float:
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
        return default

    @staticmethod
    def _normalize_channel(channel: str) -> str:
        name = str(channel or "").strip().lower()
        if not name:
            raise ValueError("channel must not be empty")
        return name


__all__ = [
    "ConnectivityChannel",
    "LocalRingBuffer",
    "OfflineLogBufferHandler",
    "OfflineModeService",
]
