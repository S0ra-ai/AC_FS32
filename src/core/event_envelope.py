"""
:brief Event envelope helpers for normalized robot traces.
:desc
    Keeps legacy Event dataclasses compatible while adding a normalized
    metadata/payload shape for Monitor, backend, and user-facing traces.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add legacy event normalization helpers
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from core.EventBus import Event


BASE_EVENT_FIELDS = {
    "source",
    "event_id",
    "timestamp",
    "trace_id",
    "correlation_id",
    "causation_id",
    "source_mode",
    "priority",
    "risk_level",
    "visibility",
    "domain",
}

VALID_SOURCE_MODES = {"real", "replay", "debug", "sim"}
VALID_PRIORITIES = {"critical", "high", "normal", "low"}
VALID_RISK_LEVELS = {"safe", "needs_confirm", "dangerous", "disabled"}
VALID_VISIBILITIES = {"monitor", "user", "backend", "internal"}


@dataclass
class EventEnvelope:
    """
    :brief Normalized event shape for trace/export surfaces.
    """

    event_id: str
    event_type: str
    domain: str
    source: str
    source_mode: str
    timestamp: float
    trace_id: str
    correlation_id: str
    causation_id: str = ""
    priority: str = "normal"
    risk_level: str = "safe"
    visibility: str = "monitor"
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """
        :brief Convert envelope to a JSON-safe dictionary.
        """
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "type": self.event_type,
            "domain": self.domain,
            "source": self.source,
            "source_mode": self.source_mode,
            "timestamp": self.timestamp,
            "trace_id": self.trace_id,
            "correlation_id": self.correlation_id,
            "causation_id": self.causation_id,
            "priority": self.priority,
            "risk_level": self.risk_level,
            "visibility": self.visibility,
            "payload": dict(self.payload),
        }


def normalize_event(event: Event) -> EventEnvelope:
    """
    :brief Convert a legacy Event dataclass to an EventEnvelope.
    :param event: Event instance to normalize.
    :return normalized EventEnvelope.
    :raises TypeError: when event is not an Event instance.
    """
    if not isinstance(event, Event):
        raise TypeError(f"normalize_event expected Event, got {type(event)!r}")

    event_type = type(event).__name__
    payload = _extract_payload(event)
    event_id = str(getattr(event, "event_id", "") or "")

    trace_id = str(
        getattr(event, "trace_id", "") or getattr(event, "task_id", "") or getattr(event, "session_id", "") or event_id
    )
    correlation_id = str(
        getattr(event, "correlation_id", "")
        or getattr(event, "action_id", "")
        or getattr(event, "step_id", "")
        or getattr(event, "confirmation_id", "")
        or getattr(event, "workflow_id", "")
        or event_id
    )

    return EventEnvelope(
        event_id=event_id,
        event_type=event_type,
        domain=_normalize_choice(getattr(event, "domain", "") or _infer_domain(event), "event"),
        source=str(getattr(event, "source", "unknown") or "unknown"),
        source_mode=_normalize_choice(getattr(event, "source_mode", "real"), "real", VALID_SOURCE_MODES),
        timestamp=float(getattr(event, "timestamp", 0.0) or 0.0),
        trace_id=trace_id,
        correlation_id=correlation_id,
        causation_id=str(getattr(event, "causation_id", "") or ""),
        priority=_normalize_choice(
            getattr(event, "priority", "") or _infer_priority(event), "normal", VALID_PRIORITIES
        ),
        risk_level=_normalize_choice(
            getattr(event, "risk_level", "") or _infer_risk_level(event), "safe", VALID_RISK_LEVELS
        ),
        visibility=_normalize_choice(getattr(event, "visibility", "monitor"), "monitor", VALID_VISIBILITIES),
        payload=payload,
    )


def classify_event_type(event_type: type[Event]) -> str:
    """
    :brief Best-effort event category for inventory and diagnostics.
    :param event_type: Event subclass.
    :return domain, command, result, telemetry, debug, or event.
    """
    name = event_type.__name__.lower()
    module = getattr(event_type, "__module__", "").lower()

    if any(token in name for token in ("result", "complete", "completed", "response", "status")):
        return "result"
    if any(
        token in name
        for token in (
            "request",
            "control",
            "command",
            "move",
            "stop",
            "goal",
            "enter",
            "exit",
            "execute",
            "abort",
            "reload",
        )
    ):
        return "command"
    if any(token in name for token in ("scan", "odometry", "sensor", "telemetry", "stream", "update")):
        return "telemetry"
    if "simulation" in module or "debug" in name:
        return "debug"
    return "domain"


def _extract_payload(event: Event) -> Dict[str, Any]:
    payload: Dict[str, Any] = {}
    items = dataclasses.asdict(event).items() if dataclasses.is_dataclass(event) else vars(event).items()
    for key, value in items:
        if key.startswith("_") or key in BASE_EVENT_FIELDS:
            continue
        payload[key] = _json_safe(value)
    return payload


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def _infer_domain(event: Event) -> str:
    module = type(event).__module__
    parts = module.split(".")
    if "pub" in parts and "event" in parts:
        index = parts.index("event")
        if index + 1 < len(parts):
            return parts[index + 1]
    if "sub" in parts:
        index = parts.index("sub")
        if index + 1 < len(parts):
            return parts[index + 1]
    return module.rsplit(".", 1)[-1] if module else "event"


def _infer_priority(event: Event) -> str:
    name = type(event).__name__.lower()
    if "fatal" in name or "emergency" in name:
        return "critical"
    if "stop" in name and bool(getattr(event, "emergency", False)):
        return "critical"
    if any(token in name for token in ("error", "shutdown", "abort", "stop")):
        return "high"
    return "normal"


def _infer_risk_level(event: Event) -> str:
    name = type(event).__name__.lower()
    if any(token in name for token in ("move", "goal", "motion", "teleop", "presetaction", "activation")):
        return "needs_confirm"
    if "emergency" in name or ("stop" in name and bool(getattr(event, "emergency", False))):
        return "safe"
    if any(token in name for token in ("shutdown", "reload", "calibration")):
        return "needs_confirm"
    return "safe"


def _normalize_choice(value: Any, default: str, allowed: Optional[set[str]] = None) -> str:
    text = str(value or default).strip()
    if not text:
        return default
    if allowed is not None and text not in allowed:
        return default
    return text
