"""
:brief PlanExecutor submodule.
:desc
    Executes accepted semantic plans through the shared Action Registry.
    It publishes real adapter events and waits for configured observation
    events before marking a step successful.

:author AI
:date 2026/04/26
:version 0.1.0
:history
    0.1.0 - 2026/04/26
        :brief Add minimal registry-backed PlanExecutor
"""

from __future__ import annotations

import importlib
import threading
import time
from dataclasses import is_dataclass
from typing import Any, Dict, List, Optional, Type

from core.EventBus import Event
from core.action_registry import ActionRegistry, load_default_registry
from core.capability_manifest import CapabilityManifest, STATUS_UNAVAILABLE, STATUS_UNSUPPORTED, load_default_manifest
from core.init.submod import SubModule
from core.pub.event.runtime import (
    PRIORITY_HIGH,
    PRIORITY_NORMAL,
    RuntimeActionResultEvent,
    RuntimeCommandEvent,
    STATUS_ACCEPTED,
    STATUS_FAILED,
    STATUS_REJECTED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    STATUS_TIMEOUT,
)
from core.pub.event.semantic import (
    PLAN_STATUS_ABORTED,
    PLAN_STATUS_FAILED,
    PLAN_STATUS_RUNNING,
    PLAN_STATUS_SUCCEEDED,
    PlanAbortEvent,
    PlanAcceptedEvent,
    PlanCandidateEvent,
    PlanFinishedEvent,
    PlanStepFinishedEvent,
    PlanStepStartedEvent,
)
from core.pub.states.semantic import (
    KEY_ACTION_REGISTRY_VERSION,
    KEY_PLAN_EXECUTOR_RUNNING,
    KEY_SEMANTIC_CURRENT_PLAN_ID,
    KEY_SEMANTIC_CURRENT_STEP_ID,
    KEY_SEMANTIC_LAST_FAILURE,
    KEY_SEMANTIC_PLAN_STATUS,
)
from sub.logger import Logger

logger = Logger.get_logger("PlanExecutor")


class PlanExecutor(SubModule):
    """
    :brief Registry-backed semantic plan executor.
    """

    def __init__(self, eventBus, stateStore, dataBuffer, streamChannel):
        super().__init__(eventBus, stateStore, dataBuffer, streamChannel)
        self.module_name = "plan_executor"
        self._registry: Optional[ActionRegistry] = None
        self._capabilities: Optional[CapabilityManifest] = None
        self._candidate_cache: Dict[str, PlanCandidateEvent] = {}
        self._worker: Optional[threading.Thread] = None
        self._abort = threading.Event()
        self._lock = threading.RLock()

    def initialize(self, **kwargs) -> None:
        self._load_config(
            "plan_executor",
            overrides=kwargs,
            defaults={
                "max_candidate_cache": 20,
                "source_mode": "real",
                "arbitration": {
                    "enabled": True,
                    "required": True,
                    "ack_timeout_ms": 500,
                },
            },
        )
        self._registry = load_default_registry()
        self._capabilities = load_default_manifest()
        self.stateStore.set(KEY_ACTION_REGISTRY_VERSION, self._registry.version)
        self.stateStore.set(KEY_PLAN_EXECUTOR_RUNNING, False)
        self.stateStore.set(KEY_SEMANTIC_PLAN_STATUS, "")
        self.subscribe_events()
        self._initialized = True
        logger.info("[PlanExecutor] initialized registry=%s", self._registry.version)

    def shutdown(self) -> None:
        if not self._initialized:
            return
        self._abort.set()
        if self._worker and self._worker.is_alive():
            self._worker.join(timeout=1.0)
        self.unsubscribe_events()
        self.stateStore.set(KEY_PLAN_EXECUTOR_RUNNING, False)
        self._initialized = False

    def restart(self, **kwargs) -> None:
        self._save_config_to_store()
        self.shutdown()
        saved = self._load_config_from_store()
        saved.update(kwargs)
        self.initialize(**saved)

    def subscribe_events(self) -> None:
        self.eventBus.subscribe(PlanCandidateEvent, self._on_plan_candidate)
        self.eventBus.subscribe(PlanAcceptedEvent, self._on_plan_accepted)
        self.eventBus.subscribe(PlanAbortEvent, self._on_plan_abort)

    def unsubscribe_events(self) -> None:
        self.eventBus.unsubscribe(PlanCandidateEvent, self._on_plan_candidate)
        self.eventBus.unsubscribe(PlanAcceptedEvent, self._on_plan_accepted)
        self.eventBus.unsubscribe(PlanAbortEvent, self._on_plan_abort)

    def _on_plan_candidate(self, event: PlanCandidateEvent) -> None:
        if not event.plan_id:
            return
        with self._lock:
            self._candidate_cache[event.plan_id] = event
            max_cache = int(self._current_config.get("max_candidate_cache", 20))
            while len(self._candidate_cache) > max_cache:
                first_key = next(iter(self._candidate_cache))
                self._candidate_cache.pop(first_key, None)

    def _on_plan_accepted(self, event: PlanAcceptedEvent) -> None:
        if not self._initialized:
            return
        with self._lock:
            if self._worker and self._worker.is_alive():
                self._publish_plan_finished(event, PLAN_STATUS_FAILED, "another plan is already running")
                return
            candidate = self._candidate_cache.get(event.plan_id)
            if candidate is None:
                self._publish_plan_finished(event, PLAN_STATUS_FAILED, f"plan '{event.plan_id}' is not cached")
                return
            self._abort.clear()
            self._worker = threading.Thread(
                target=self._execute_plan,
                args=(candidate, event),
                name=f"plan-executor-{event.plan_id}",
                daemon=True,
            )
            self._worker.start()

    def _on_plan_abort(self, event: PlanAbortEvent) -> None:
        if event.plan_id == self.stateStore.get(KEY_SEMANTIC_CURRENT_PLAN_ID, ""):
            self._abort.set()

    def _execute_plan(self, candidate: PlanCandidateEvent, accepted: PlanAcceptedEvent) -> None:
        start = time.perf_counter()
        self.stateStore.set(KEY_PLAN_EXECUTOR_RUNNING, True)
        self.stateStore.set(KEY_SEMANTIC_CURRENT_PLAN_ID, candidate.plan_id)
        self.stateStore.set(KEY_SEMANTIC_PLAN_STATUS, PLAN_STATUS_RUNNING)
        try:
            steps = candidate.steps or []
            if not steps:
                self._finish(candidate, PLAN_STATUS_FAILED, "plan has no steps", start)
                return

            for index, step in enumerate(steps):
                if self._abort.is_set():
                    self._finish(candidate, PLAN_STATUS_ABORTED, "plan aborted", start)
                    return
                success, message = self._execute_step(candidate, step, index, len(steps))
                if not success:
                    self._finish(candidate, PLAN_STATUS_FAILED, message, start, failed_step_id=str(step.get("id", "")))
                    return

            self._finish(candidate, PLAN_STATUS_SUCCEEDED, "plan succeeded", start)
        finally:
            self.stateStore.set(KEY_PLAN_EXECUTOR_RUNNING, False)
            self.stateStore.set(KEY_SEMANTIC_CURRENT_STEP_ID, "")

    def _execute_step(
        self, candidate: PlanCandidateEvent, step: Dict[str, Any], index: int, total: int
    ) -> tuple[bool, str]:
        assert self._registry is not None
        assert self._capabilities is not None
        op = str(step.get("op", ""))
        step_id = str(step.get("id", f"step-{index + 1}"))
        params = step.get("params", {}) if isinstance(step.get("params", {}), dict) else {}
        self.stateStore.set(KEY_SEMANTIC_CURRENT_STEP_ID, step_id)

        action = self._registry.get(op)
        if action is None:
            return False, f"unknown action op: {op}"

        source_mode = str(step.get("source_mode", self._current_config.get("source_mode", "real")))
        capability = self._capabilities.evaluate(
            action.get("capability_required", ""),
            self.stateStore,
            self.get_effective_platform(),
            source_mode,
        )
        if capability.status in {STATUS_UNSUPPORTED, STATUS_UNAVAILABLE}:
            return False, capability.reason

        self.eventBus.publish(
            PlanStepStartedEvent(
                source=self.module_name,
                trace_id=candidate.trace_id,
                correlation_id=step_id,
                plan_id=candidate.plan_id,
                step_id=step_id,
                action_id=step_id,
                op=op,
                params=params,
                step_index=index,
                total_steps=total,
                risk_level=action.get("risk_level", "safe"),
            )
        )

        observation_cls = self._resolve_event_class(action.get("observation", {}).get("event", ""))
        observer = (
            _ObservationWaiter(
                self.eventBus,
                observation_cls,
                predicate=self._build_observation_predicate(observation_cls, op, step_id),
            )
            if observation_cls
            else None
        )
        if observer:
            observer.subscribe()
        try:
            accepted, arbitration_message = self._submit_arbitrated_command(candidate, step_id, op, params, action)
            if not accepted:
                self.eventBus.publish(
                    PlanStepFinishedEvent(
                        source=self.module_name,
                        trace_id=candidate.trace_id,
                        correlation_id=step_id,
                        plan_id=candidate.plan_id,
                        step_id=step_id,
                        action_id=step_id,
                        op=op,
                        status=STATUS_REJECTED,
                        message=arbitration_message,
                        risk_level=action.get("risk_level", "safe"),
                    )
                )
                self.eventBus.publish(
                    RuntimeActionResultEvent(
                        source=self.module_name,
                        trace_id=candidate.trace_id,
                        correlation_id=step_id,
                        command_id=step_id,
                        domain=self._domain_for_op(op),
                        op=op,
                        status=STATUS_REJECTED,
                        message=arbitration_message,
                    )
                )
                return False, arbitration_message

            adapter_event = self._build_adapter_event(action, params)
            self.eventBus.publish(adapter_event)
            self.eventBus.publish(
                RuntimeActionResultEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    causation_id=adapter_event.event_id,
                    command_id=step_id,
                    domain=self._domain_for_op(op),
                    op=op,
                    status=STATUS_ACCEPTED,
                    message="action dispatched; waiting for observation",
                )
            )

            timeout_s = max(0.1, float(action.get("timeout_ms", 30000)) / 1000.0)
            observed = observer.wait(timeout_s) if observer else None
            if observer and observed is None:
                status = STATUS_TIMEOUT
                message = f"step timed out waiting for {observation_cls.__name__}"
                success = False
            else:
                status, message, success = self._resolve_observation_status(observed)
            observation = _event_to_observation(observed)
            self.eventBus.publish(
                PlanStepFinishedEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    plan_id=candidate.plan_id,
                    step_id=step_id,
                    action_id=step_id,
                    op=op,
                    status=status,
                    message=message,
                    observation=observation,
                    risk_level=action.get("risk_level", "safe"),
                )
            )
            self.eventBus.publish(
                RuntimeActionResultEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    causation_id=adapter_event.event_id,
                    command_id=step_id,
                    domain=self._domain_for_op(op),
                    op=op,
                    status=status,
                    message=message,
                    observation=observation,
                )
            )
            return success, message
        except Exception as exc:
            message = str(exc)
            self.eventBus.publish(
                PlanStepFinishedEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    plan_id=candidate.plan_id,
                    step_id=step_id,
                    action_id=step_id,
                    op=op,
                    status=STATUS_FAILED,
                    message=message,
                    risk_level=action.get("risk_level", "safe"),
                )
            )
            self.eventBus.publish(
                RuntimeActionResultEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    command_id=step_id,
                    domain=self._domain_for_op(op),
                    op=op,
                    status=STATUS_FAILED,
                    message=message,
                )
            )
            return False, message
        finally:
            if observer:
                observer.unsubscribe()

    def _build_adapter_event(self, action: Dict[str, Any], params: Dict[str, Any]) -> Event:
        event_cls = self._resolve_event_class(action.get("adapter_target", ""))
        if event_cls is None:
            raise ValueError(f"adapter target not found: {action.get('adapter_target')}")
        kwargs: Dict[str, Any] = {"source": self.module_name}
        for event_field, source in action.get("adapter_params", {}).items():
            kwargs[event_field] = params[source] if isinstance(source, str) and source in params else source
        return event_cls(**kwargs)

    def _submit_arbitrated_command(
        self,
        candidate: PlanCandidateEvent,
        step_id: str,
        op: str,
        params: Dict[str, Any],
        action: Dict[str, Any],
    ) -> tuple[bool, str]:
        arbitration = self._current_config.get("arbitration", {})
        if not arbitration.get("enabled", True):
            return True, "arbitration disabled"
        waiter = _ObservationWaiter(
            self.eventBus,
            RuntimeActionResultEvent,
            predicate=lambda event: event.source == "event_runtime" and event.command_id == step_id,
        )
        waiter.subscribe()
        try:
            self.eventBus.publish(
                RuntimeCommandEvent(
                    source=self.module_name,
                    trace_id=candidate.trace_id,
                    correlation_id=step_id,
                    command_id=step_id,
                    domain=self._domain_for_op(op),
                    op=op,
                    params=params,
                    owner=self.module_name,
                    timeout_ms=int(action.get("timeout_ms", 30000)),
                    expected_observation=action.get("observation", {}).get("event", ""),
                    priority=PRIORITY_HIGH if action.get("risk_level") == "dangerous" else PRIORITY_NORMAL,
                    risk_level=action.get("risk_level", "safe"),
                )
            )
            ack_timeout = max(0.01, float(arbitration.get("ack_timeout_ms", 500)) / 1000.0)
            result = waiter.wait(ack_timeout)
            if isinstance(result, RuntimeActionResultEvent):
                return result.status == STATUS_ACCEPTED, result.message
            if arbitration.get("required", True):
                return False, "command arbitration did not acknowledge the step"
            return True, "arbitration unavailable"
        finally:
            waiter.unsubscribe()

    @staticmethod
    def _domain_for_op(op: str) -> str:
        if op.startswith("move.") or op.startswith("navigation."):
            return "motion"
        if op.startswith("mapping."):
            return "mapping"
        if op.startswith("voice."):
            return "voice"
        if op.startswith("peripheral."):
            return "peripheral"
        return "semantic"

    @staticmethod
    def _resolve_event_class(import_path: str) -> Optional[Type[Event]]:
        if not import_path:
            return None
        module_path, class_name = import_path.rsplit(".", 1)
        module = importlib.import_module(module_path)
        event_cls = getattr(module, class_name)
        if not issubclass(event_cls, Event):
            raise TypeError(f"{import_path} is not an Event")
        return event_cls

    def _build_observation_predicate(self, observation_cls: Type[Event], op: str, step_id: str):
        if observation_cls is RuntimeActionResultEvent:
            return lambda event: (
                event.source != self.module_name
                and event.op == op
                and event.correlation_id in {"", step_id}
                and event.status not in {STATUS_ACCEPTED, STATUS_RUNNING}
            )
        return None

    @staticmethod
    def _resolve_observation_status(event: Optional[Event]) -> tuple[str, str, bool]:
        if isinstance(event, RuntimeActionResultEvent):
            message = event.message or f"runtime action result: {event.status}"
            return event.status, message, event.status == STATUS_SUCCEEDED
        if event is not None and hasattr(event, "success") and getattr(event, "success") is False:
            message = getattr(event, "message", "") or "observation reported failure"
            return STATUS_FAILED, message, False
        return STATUS_SUCCEEDED, "step succeeded", True

    def _finish(
        self,
        candidate: PlanCandidateEvent,
        status: str,
        summary: str,
        start: float,
        failed_step_id: str = "",
    ) -> None:
        elapsed_ms = (time.perf_counter() - start) * 1000
        self.stateStore.set(KEY_SEMANTIC_PLAN_STATUS, status)
        if status == PLAN_STATUS_FAILED:
            self.stateStore.set(KEY_SEMANTIC_LAST_FAILURE, summary)
        self.eventBus.publish(
            PlanFinishedEvent(
                source=self.module_name,
                trace_id=candidate.trace_id,
                correlation_id=candidate.plan_id,
                plan_id=candidate.plan_id,
                status=status,
                summary=summary,
                failed_step_id=failed_step_id,
                elapsed_ms=elapsed_ms,
            )
        )

    def _publish_plan_finished(self, event: PlanAcceptedEvent, status: str, summary: str) -> None:
        self.eventBus.publish(
            PlanFinishedEvent(
                source=self.module_name,
                trace_id=event.trace_id,
                correlation_id=event.plan_id,
                plan_id=event.plan_id,
                status=status,
                summary=summary,
            )
        )


class _ObservationWaiter:
    def __init__(self, event_bus, event_cls, predicate=None):
        self._event_bus = event_bus
        self._event_cls = event_cls
        self._predicate = predicate
        self._event = threading.Event()
        self.observed = None

    def subscribe(self):
        self._event_bus.subscribe(self._event_cls, self._on_event)

    def unsubscribe(self):
        self._event_bus.unsubscribe(self._event_cls, self._on_event)

    def wait(self, timeout_s: float):
        self._event.wait(timeout_s)
        return self.observed

    def _on_event(self, event):
        if self._predicate and not self._predicate(event):
            return
        self.observed = event
        self._event.set()


def _event_to_observation(event: Optional[Event]) -> Dict[str, Any]:
    if event is None:
        return {}
    data: Dict[str, Any] = {"event_type": type(event).__name__, "event_id": event.event_id}
    values = event.__dict__
    for key, value in values.items():
        if key.startswith("_") or key in {"source", "event_id", "timestamp"}:
            continue
        data[key] = value
    return data


__all__ = ["PlanExecutor"]
