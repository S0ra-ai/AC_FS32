"""
:brief Semantic planning and plan execution events.
:desc
    Shared semantic/plan trace contracts used by robot edge, backend,
    Monitor, and user frontend.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add shared semantic plan events
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from core.pub.event.runtime import RuntimeMetadataEvent


PLAN_STATUS_PREVIEW = "preview"
PLAN_STATUS_ACCEPTED = "accepted"
PLAN_STATUS_REJECTED = "rejected"
PLAN_STATUS_RUNNING = "running"
PLAN_STATUS_SUCCEEDED = "succeeded"
PLAN_STATUS_FAILED = "failed"
PLAN_STATUS_ABORTED = "aborted"


@dataclass
class SemanticRequestEvent(RuntimeMetadataEvent):
    """
    :brief Semantic planning request from voice/text/backend/Monitor.
    """

    text: str = ""
    request_id: str = ""
    entrypoint: str = "text"
    context: Dict[str, Any] = field(default_factory=dict)
    domain: str = "semantic"

    def __post_init__(self):
        super().__post_init__()
        if not self.request_id:
            self.request_id = self.correlation_id


@dataclass
class PlanCandidateEvent(RuntimeMetadataEvent):
    """
    :brief Candidate plan produced by semantic planner.
    """

    request_id: str = ""
    plan_id: str = ""
    summary: str = ""
    risk_level: str = "safe"
    confidence: float = 0.0
    requires_confirmation: bool = False
    steps: List[Dict[str, Any]] = field(default_factory=list)
    alternatives: List[Dict[str, Any]] = field(default_factory=list)
    domain: str = "semantic"


@dataclass
class PlanAcceptedEvent(RuntimeMetadataEvent):
    """
    :brief User/operator accepted a plan.
    """

    request_id: str = ""
    plan_id: str = ""
    accepted_by: str = ""
    confirmation_id: str = ""
    domain: str = "semantic"


@dataclass
class PlanRejectedEvent(RuntimeMetadataEvent):
    """
    :brief Plan was rejected or timed out.
    """

    request_id: str = ""
    plan_id: str = ""
    reason: str = ""
    rejected_by: str = ""
    domain: str = "semantic"


@dataclass
class PlanStepStartedEvent(RuntimeMetadataEvent):
    """
    :brief PlanExecutor started a step.
    """

    plan_id: str = ""
    step_id: str = ""
    action_id: str = ""
    op: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    step_index: int = 0
    total_steps: int = 0
    domain: str = "semantic"


@dataclass
class PlanStepFinishedEvent(RuntimeMetadataEvent):
    """
    :brief PlanExecutor finished a step.
    """

    plan_id: str = ""
    step_id: str = ""
    action_id: str = ""
    op: str = ""
    status: str = ""
    message: str = ""
    observation: Dict[str, Any] = field(default_factory=dict)
    elapsed_ms: float = 0.0
    domain: str = "semantic"


@dataclass
class PlanFinishedEvent(RuntimeMetadataEvent):
    """
    :brief Plan finished with a terminal state.
    """

    plan_id: str = ""
    status: str = PLAN_STATUS_SUCCEEDED
    summary: str = ""
    failed_step_id: str = ""
    elapsed_ms: float = 0.0
    domain: str = "semantic"


@dataclass
class PlanAbortEvent(RuntimeMetadataEvent):
    """
    :brief Request to abort a running plan.
    """

    plan_id: str = ""
    reason: str = "user"
    requested_by: str = ""
    domain: str = "semantic"


@dataclass
class PlanTraceEvent(RuntimeMetadataEvent):
    """
    :brief Generic semantic plan trace payload.
    """

    plan_id: str = ""
    step_id: str = ""
    trace_type: str = ""
    user_visible: bool = False
    summary: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    domain: str = "semantic"
