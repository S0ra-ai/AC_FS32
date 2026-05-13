"""
:brief Governed event runtime helpers.
:desc
    Provides command arbitration, managed slow-path dispatch, and local trace
    recording around the existing synchronous EventBus.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add arbitration, dispatcher, and trace recorder
"""

from __future__ import annotations

import json
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.EventBus import Event, EventBus
from core.event_envelope import normalize_event
from core.init.submod import SubModule
from core.pub.event.runtime import (
    PRIORITY_CRITICAL,
    PRIORITY_HIGH,
    PRIORITY_LOW,
    PRIORITY_NORMAL,
    RuntimeActionResultEvent,
    RuntimeCommandEvent,
    RuntimeTraceEvent,
    STATUS_ACCEPTED,
    STATUS_ABORTED,
    STATUS_FAILED,
    STATUS_REJECTED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    STATUS_SUPERSEDED,
    STATUS_TIMEOUT,
    result_from_command,
)

PRIORITY_ORDER = {
    PRIORITY_CRITICAL: 0,
    PRIORITY_HIGH: 1,
    PRIORITY_NORMAL: 2,
    PRIORITY_LOW: 3,
}


@dataclass
class ArbitrationState:
    """
    :brief Current command owner state.
    """

    owner: str = ""
    command_id: str = ""
    op: str = ""
    priority: str = PRIORITY_NORMAL
    expires_at: float = 0.0


class CommandArbitrator:
    """
    :brief Single-owner command arbitration for movement/control domains.
    """

    def __init__(self, event_bus: EventBus):
        self._event_bus = event_bus
        self._lock = threading.RLock()
        self._active_by_domain: Dict[str, ArbitrationState] = {}

    def submit(self, command: RuntimeCommandEvent) -> bool:
        """
        :brief Accept or reject a command based on owner/priority.
        :return True if accepted.
        """
        now = time.time()
        owner = command.owner or command.source
        with self._lock:
            active = self._active_by_domain.get(command.domain)
            if active and active.expires_at <= now:
                self._active_by_domain.pop(command.domain, None)
                active = None

            if active and not self._can_preempt(command, active):
                self._event_bus.publish(
                    result_from_command(
                        command,
                        STATUS_REJECTED,
                        f"Command rejected: domain '{command.domain}' is owned by '{active.owner}'",
                        {"active_owner": active.owner, "active_command_id": active.command_id},
                        error_code="COMMAND_CONFLICT",
                    )
                )
                return False

            if active and active.command_id != command.command_id:
                self._event_bus.publish(
                    RuntimeActionResultEvent(
                        source="event_runtime",
                        trace_id=command.trace_id,
                        correlation_id=active.command_id,
                        causation_id=command.event_id,
                        source_mode=command.source_mode,
                        priority=command.priority,
                        risk_level=command.risk_level,
                        visibility=command.visibility,
                        domain=command.domain,
                        command_id=active.command_id,
                        op=active.op,
                        status=STATUS_SUPERSEDED,
                        message=f"Command superseded by {owner}",
                    )
                )

            timeout_s = max(0.1, command.timeout_ms / 1000.0)
            self._active_by_domain[command.domain] = ArbitrationState(
                owner=owner,
                command_id=command.command_id,
                op=command.op,
                priority=command.priority,
                expires_at=now + timeout_s,
            )

        self._event_bus.publish(result_from_command(command, STATUS_ACCEPTED, "Command accepted"))
        return True

    def complete(self, result: RuntimeActionResultEvent) -> None:
        """
        :brief Release ownership when a terminal result is observed.
        """
        if result.status not in {
            STATUS_SUCCEEDED,
            STATUS_FAILED,
            STATUS_REJECTED,
            STATUS_TIMEOUT,
            STATUS_SUPERSEDED,
            STATUS_ABORTED,
        }:
            return
        with self._lock:
            active = self._active_by_domain.get(result.domain)
            if active and active.command_id == result.command_id:
                self._active_by_domain.pop(result.domain, None)

    def get_active(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {domain: state.__dict__.copy() for domain, state in self._active_by_domain.items()}

    def _can_preempt(self, command: RuntimeCommandEvent, active: ArbitrationState) -> bool:
        if command.preempt:
            return True
        if command.priority == PRIORITY_CRITICAL:
            return True
        new_rank = PRIORITY_ORDER.get(command.priority, PRIORITY_ORDER[PRIORITY_NORMAL])
        old_rank = PRIORITY_ORDER.get(active.priority, PRIORITY_ORDER[PRIORITY_NORMAL])
        return new_rank < old_rank


@dataclass(order=True)
class _QueuedCommand:
    priority_rank: int
    sequence: int
    command: RuntimeCommandEvent = field(compare=False)
    handler: Callable[[RuntimeCommandEvent], Dict[str, Any] | None] = field(compare=False)


class ManagedEventDispatcher:
    """
    :brief Priority dispatcher for slow/remote command handlers.
    """

    def __init__(
        self,
        event_bus: EventBus,
        queue_name: str = "event_runtime",
        max_queue_size: int = 100,
    ):
        self._event_bus = event_bus
        self._queue_name = queue_name
        self._queue: queue.PriorityQueue[_QueuedCommand] = queue.PriorityQueue(maxsize=max_queue_size)
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._sequence = 0
        self._lock = threading.Lock()
        self._dropped = 0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"dispatcher-{self._queue_name}", daemon=True)
        self._thread.start()

    def shutdown(self, drain_timeout: float = 1.0) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=drain_timeout)

    def submit(
        self,
        command: RuntimeCommandEvent,
        handler: Callable[[RuntimeCommandEvent], Dict[str, Any] | None],
    ) -> bool:
        """
        :brief Queue a slow-path command for managed execution.
        """
        with self._lock:
            self._sequence += 1
            item = _QueuedCommand(
                PRIORITY_ORDER.get(command.priority, PRIORITY_ORDER[PRIORITY_NORMAL]),
                self._sequence,
                command,
                handler,
            )
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            with self._lock:
                self._dropped += 1
            self._event_bus.publish(
                result_from_command(
                    command,
                    STATUS_REJECTED,
                    f"Queue '{self._queue_name}' is full",
                    {"queue": self._queue_name},
                    error_code="QUEUE_FULL",
                )
            )
            return False

        self._event_bus.publish(result_from_command(command, STATUS_ACCEPTED, f"Queued in {self._queue_name}"))
        return True

    def stats(self) -> Dict[str, int | str]:
        with self._lock:
            dropped = self._dropped
        return {
            "queue_name": self._queue_name,
            "queued": self._queue.qsize(),
            "dropped": dropped,
        }

    def _run(self) -> None:
        while not self._stop.is_set() or not self._queue.empty():
            try:
                item = self._queue.get(timeout=0.05)
            except queue.Empty:
                continue
            self._execute(item)
            self._queue.task_done()

    def _execute(self, item: _QueuedCommand) -> None:
        command = item.command
        start = time.perf_counter()
        self._event_bus.publish(result_from_command(command, STATUS_RUNNING, "Command running"))
        try:
            observation = item.handler(command) or {}
            elapsed_ms = (time.perf_counter() - start) * 1000
            if elapsed_ms > command.timeout_ms:
                self._event_bus.publish(
                    result_from_command(
                        command,
                        STATUS_TIMEOUT,
                        f"Command timed out after {elapsed_ms:.0f}ms",
                        observation,
                        elapsed_ms=elapsed_ms,
                        error_code="COMMAND_TIMEOUT",
                    )
                )
            else:
                self._event_bus.publish(
                    result_from_command(
                        command,
                        STATUS_SUCCEEDED,
                        "Command succeeded",
                        observation,
                        elapsed_ms=elapsed_ms,
                    )
                )
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            self._event_bus.publish(
                result_from_command(
                    command,
                    STATUS_FAILED,
                    str(exc),
                    elapsed_ms=elapsed_ms,
                    error_code=type(exc).__name__,
                )
            )


class TraceRecorder:
    """
    :brief Local JSONL trace recorder with bounded retention.
    """

    def __init__(
        self,
        event_bus: EventBus,
        trace_dir: Path,
        retention_seconds: int = 24 * 60 * 60,
        max_memory_records: int = 500,
    ):
        self._event_bus = event_bus
        self._trace_dir = trace_dir
        self._retention_seconds = retention_seconds
        self._max_memory_records = max_memory_records
        self._lock = threading.RLock()
        self._records: List[Dict[str, Any]] = []
        self._trace_file = self._trace_dir / "event_trace.jsonl"
        self._running = False

    def start(self) -> None:
        self._trace_dir.mkdir(parents=True, exist_ok=True)
        self._purge_expired()
        self._event_bus.subscribe(Event, self._on_event)
        self._running = True

    def shutdown(self) -> None:
        if self._running:
            self._event_bus.unsubscribe(Event, self._on_event)
        self._running = False

    def recent(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._records[-limit:])

    def _on_event(self, event: Event) -> None:
        if isinstance(event, RuntimeTraceEvent):
            return
        envelope = normalize_event(event).to_dict()
        record = {
            "trace_id": envelope["trace_id"],
            "event_id": envelope["event_id"],
            "event_type": envelope["event_type"],
            "source_mode": envelope["source_mode"],
            "timestamp": envelope["timestamp"],
            "domain": envelope["domain"],
            "priority": envelope["priority"],
            "risk_level": envelope["risk_level"],
            "payload": envelope["payload"],
        }
        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            self._records.append(record)
            if len(self._records) > self._max_memory_records:
                del self._records[: len(self._records) - self._max_memory_records]
            with self._trace_file.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    def _purge_expired(self) -> None:
        cutoff = time.time() - self._retention_seconds
        for path in self._trace_dir.glob("*.jsonl"):
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
            except OSError:
                continue


__all__ = [
    "CommandArbitrator",
    "EventRuntimeModule",
    "ManagedEventDispatcher",
    "TraceRecorder",
]


class EventRuntimeModule(SubModule):
    """
    :brief SubModule wrapper for event governance runtime.
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "event_runtime"
        self._arbitrator = CommandArbitrator(eventBus)
        self._dispatcher: Optional[ManagedEventDispatcher] = None
        self._trace_recorder: Optional[TraceRecorder] = None

    def initialize(self, **kwargs) -> None:
        defaults = {
            "handler_warning_budget_ms": 50,
            "dispatcher": {
                "enabled": True,
                "queue_name": "event_runtime",
                "max_queue_size": 100,
            },
            "trace": {
                "enabled": True,
                "retention_seconds": 86400,
                "max_memory_records": 500,
                "dir": "data/traces/event_runtime",
            },
        }
        config = self._load_config("event_runtime", overrides=kwargs, defaults=defaults)

        self.eventBus.set_handler_warning_budget_ms(float(config.get("handler_warning_budget_ms", 50)))
        dispatcher_cfg = config.get("dispatcher", {})
        if dispatcher_cfg.get("enabled", True):
            self._dispatcher = ManagedEventDispatcher(
                self.eventBus,
                queue_name=str(dispatcher_cfg.get("queue_name", "event_runtime")),
                max_queue_size=int(dispatcher_cfg.get("max_queue_size", 100)),
            )
            self._dispatcher.start()

        trace_cfg = config.get("trace", {})
        if trace_cfg.get("enabled", True):
            trace_dir = self._resolve_trace_dir(str(trace_cfg.get("dir", "data/traces/event_runtime")))
            self._trace_recorder = TraceRecorder(
                self.eventBus,
                trace_dir,
                retention_seconds=int(trace_cfg.get("retention_seconds", 86400)),
                max_memory_records=int(trace_cfg.get("max_memory_records", 500)),
            )
            self._trace_recorder.start()

        self.eventBus.subscribe(RuntimeCommandEvent, self._on_runtime_command)
        self.eventBus.subscribe(RuntimeActionResultEvent, self._on_action_result)
        self.stateStore.set("event_runtime.initialized", True)
        self.stateStore.set("event_runtime.trace.enabled", bool(self._trace_recorder))
        self.stateStore.set("event_runtime.dispatcher.enabled", bool(self._dispatcher))
        self._initialized = True

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self.eventBus.unsubscribe(RuntimeCommandEvent, self._on_runtime_command)
        self.eventBus.unsubscribe(RuntimeActionResultEvent, self._on_action_result)
        if self._trace_recorder:
            self._trace_recorder.shutdown()
        if self._dispatcher:
            self._dispatcher.shutdown()
        self.stateStore.set("event_runtime.initialized", False)
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def submit_command(self, command: RuntimeCommandEvent) -> bool:
        """
        :brief Submit a normalized command to arbitration.
        """
        return self._arbitrator.submit(command)

    def complete_command(self, result: RuntimeActionResultEvent) -> None:
        """
        :brief Release ownership for terminal command results.
        """
        self._arbitrator.complete(result)

    def get_diagnostics(self) -> Dict[str, Any]:
        """
        :brief Return runtime diagnostics for Monitor.
        """
        return {
            "initialized": self._initialized,
            "active_commands": self._arbitrator.get_active(),
            "dispatcher": self._dispatcher.stats() if self._dispatcher else None,
            "trace_recent": self._trace_recorder.recent(20) if self._trace_recorder else [],
            "handler_diagnostics": self.eventBus.get_handler_diagnostics(),
        }

    def _on_action_result(self, event: RuntimeActionResultEvent) -> None:
        self._arbitrator.complete(event)

    def _on_runtime_command(self, event: RuntimeCommandEvent) -> None:
        if event.source == self.module_name:
            return
        self.submit_command(event)

    def _resolve_trace_dir(self, path_value: str) -> Path:
        path = Path(path_value)
        if path.is_absolute():
            return path
        try:
            from config import PROJECT_ROOT

            return PROJECT_ROOT / path
        except Exception:
            return Path.cwd() / path
