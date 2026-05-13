"""
:brief Runtime command, result, observation, and trace events.
:desc
    Shared events for the governed event runtime. These events are the
    normalized command/result layer above legacy module-specific events.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add command/result/observation/trace event contracts
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict

from core.EventBus import Event


STATUS_ACCEPTED = "accepted"
STATUS_RUNNING = "running"
STATUS_SUCCEEDED = "succeeded"
STATUS_FAILED = "failed"
STATUS_REJECTED = "rejected"
STATUS_TIMEOUT = "timeout"
STATUS_ABORTED = "aborted"
STATUS_SUPERSEDED = "superseded"

PRIORITY_CRITICAL = "critical"
PRIORITY_HIGH = "high"
PRIORITY_NORMAL = "normal"
PRIORITY_LOW = "low"

RISK_SAFE = "safe"
RISK_NEEDS_CONFIRM = "needs_confirm"
RISK_DANGEROUS = "dangerous"
RISK_DISABLED = "disabled"


@dataclass
class RuntimeMetadataEvent(Event):
    """
    :brief Base class for new normalized runtime events.
    """

    trace_id: str = ""
    correlation_id: str = ""
    causation_id: str = ""
    source_mode: str = "real"
    priority: str = PRIORITY_NORMAL
    risk_level: str = RISK_SAFE
    visibility: str = "monitor"
    domain: str = "runtime"

    def __post_init__(self):
        super().__post_init__()
        if not self.trace_id:
            self.trace_id = self.event_id
        if not self.correlation_id:
            self.correlation_id = self.event_id


@dataclass
class RuntimeCommandEvent(RuntimeMetadataEvent):
    """
    :brief Normalized command request.
    """

    command_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    op: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    owner: str = ""
    timeout_ms: int = 30000
    expected_observation: str = ""
    preempt: bool = False

    def __post_init__(self):
        super().__post_init__()
        if self.correlation_id == self.event_id:
            self.correlation_id = self.command_id


@dataclass
class RuntimeActionResultEvent(RuntimeMetadataEvent):
    """
    :brief Explicit outcome for a command/action.
    """

    command_id: str = ""
    op: str = ""
    status: str = STATUS_ACCEPTED
    message: str = ""
    observation: Dict[str, Any] = field(default_factory=dict)
    elapsed_ms: float = 0.0
    error_code: str = ""

    def __post_init__(self):
        super().__post_init__()
        if self.command_id and self.correlation_id == self.event_id:
            self.correlation_id = self.command_id


@dataclass
class RuntimeObservationEvent(RuntimeMetadataEvent):
    """
    :brief Observation produced by robot modules while a command/task runs.
    """

    observation_type: str = ""
    command_id: str = ""
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeTraceEvent(RuntimeMetadataEvent):
    """
    :brief Normalized trace record for Monitor/backend/user timelines.
    """

    record_type: str = "event"
    task_id: str = ""
    plan_id: str = ""
    step_id: str = ""
    action_id: str = ""
    status: str = ""
    summary: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeHandlerSlowEvent(RuntimeMetadataEvent):
    """
    :brief Diagnostic event emitted when a synchronous handler exceeds budget.
    """

    handler: str = ""
    handled_event_type: str = ""
    handled_event_id: str = ""
    elapsed_ms: float = 0.0
    budget_ms: float = 50.0
    domain: str = "event_runtime"
    priority: str = PRIORITY_LOW


@dataclass
class RuntimeQueueStatusEvent(RuntimeMetadataEvent):
    """
    :brief Managed dispatcher queue diagnostic.
    """

    queue_name: str = ""
    queued: int = 0
    active: int = 0
    dropped: int = 0
    domain: str = "event_runtime"


def result_from_command(
    command: RuntimeCommandEvent,
    status: str,
    message: str = "",
    observation: Dict[str, Any] | None = None,
    elapsed_ms: float = 0.0,
    error_code: str = "",
) -> RuntimeActionResultEvent:
    """
    :brief Build a result event preserving command trace metadata.
    """
    return RuntimeActionResultEvent(
        source="event_runtime",
        trace_id=command.trace_id,
        correlation_id=command.command_id,
        causation_id=command.event_id,
        source_mode=command.source_mode,
        priority=command.priority,
        risk_level=command.risk_level,
        visibility=command.visibility,
        domain=command.domain,
        command_id=command.command_id,
        op=command.op,
        status=status,
        message=message,
        observation=observation or {},
        elapsed_ms=elapsed_ms,
        error_code=error_code,
        timestamp=time.time(),
    )
