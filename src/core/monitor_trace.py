"""
:brief Monitor task trace normalization helpers.
:desc Extracts semantic/runtime/navigation/exploration event history into a compact task trace.

:author AI
:date 2026/04/27
:version 0.1.0
:history
    0.1.0 - 2026/04/27
        :brief Extract task trace builder from MonitorAPI
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

TRACE_EVENT_TYPES = {
    "SemanticRequestEvent",
    "PlanCandidateEvent",
    "PlanAcceptedEvent",
    "PlanRejectedEvent",
    "PlanStepStartedEvent",
    "PlanStepFinishedEvent",
    "PlanFinishedEvent",
    "PlanAbortEvent",
    "RuntimeCommandEvent",
    "RuntimeActionResultEvent",
    "NavigationStatusEvent",
    "ExplorationStatusEvent",
}


def build_task_trace(events: Iterable[Dict[str, Any]], limit: int = 80) -> Dict[str, Any]:
    """
    :brief Build a normalized task trace response.
    :param events: Monitor event history entries
    :param limit: Maximum number of returned items
    :return: {items,total,latest}
    """
    limit = max(1, min(int(limit or 80), 300))
    items: List[Dict[str, Any]] = []
    for event in events:
        event_type = event.get("event_type") or event.get("type") or ""
        if event_type not in TRACE_EVENT_TYPES:
            continue
        status = event.get("status") or event.get("plan_status") or ""
        items.append(
            {
                "event_type": event_type,
                "timestamp": event.get("timestamp", 0),
                "trace_id": event.get("trace_id", ""),
                "correlation_id": event.get("correlation_id", ""),
                "request_id": event.get("request_id", ""),
                "plan_id": event.get("plan_id", ""),
                "step_id": event.get("step_id", ""),
                "command_id": event.get("command_id", ""),
                "op": event.get("op", ""),
                "status": status,
                "summary": event.get("summary", ""),
                "message": event.get("message", ""),
                "reason": event.get("reason", ""),
                "distance_remaining": event.get("distance_remaining"),
                "progress": event.get("progress"),
                "failed_step_id": event.get("failed_step_id", ""),
                "source_mode": event.get("source_mode", ""),
            }
        )
    return {
        "items": items[-limit:],
        "total": len(items),
        "latest": items[-1] if items else {},
    }
